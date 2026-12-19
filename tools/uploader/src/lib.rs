use biliup::{
    client::StatelessClient,
    credential::{self, Credential},
    uploader::{VideoFile, bilibili::Studio, line::Probe},
};
use futures::StreamExt;
use pyo3::{exceptions::PyRuntimeError, prelude::*};
use serde_json::{Value, json};
use std::{future::Future, path::PathBuf, time::Duration};

fn run<T: Send>(py: Python<'_>, job: impl Future<Output = PyResult<T>> + Send) -> PyResult<T> {
    py.detach(move || {
        tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .enable_all()
            .build()?
            .block_on(job)
    })
}

fn qr_png(url: &str) -> PyResult<Vec<u8>> {
    let qr = qrcode::QrCode::new(url).map_err(|_| PyRuntimeError::new_err("Invalid QR data"))?;
    let side = (qr.width() + 8) * 6;
    let mut pixels = vec![255; side * side];
    for y in 24..side - 24 {
        for x in 24..side - 24 {
            if qr[(x / 6 - 4, y / 6 - 4)] == qrcode::Color::Dark {
                pixels[y * side + x] = 0;
            }
        }
    }
    let mut out = Vec::new();
    png::Encoder::new(&mut out, side as u32, side as u32)
        .write_header()
        .and_then(|mut w| w.write_image_data(&pixels))
        .map_err(|_| PyRuntimeError::new_err("QR image encoding failed"))?;
    Ok(out)
}

#[pyfunction]
fn login(py: Python<'_>, cookies: PathBuf, show: Py<PyAny>, cancelled: Py<PyAny>) -> PyResult<()> {
    run(py, async move {
        let is_cancelled = || Python::attach(|py| cancelled.call0(py)?.is_truthy(py));
        let scan = async {
            let client = Credential::new(None);
            let value = tokio::time::timeout(Duration::from_secs(15), client.get_qrcode())
                .await
                .map_err(|_| PyRuntimeError::new_err("QR request timed out"))?
                .map_err(|_| PyRuntimeError::new_err("QR request failed"))?;
            let image = qr_png(
                value["data"]["url"]
                    .as_str()
                    .ok_or_else(|| PyRuntimeError::new_err("Missing QR URL"))?,
            )?;
            Python::attach(|py| show.call1(py, (pyo3::types::PyBytes::new(py, &image),)))?;
            client
                .login_by_qrcode(value)
                .await
                .map_err(|_| PyRuntimeError::new_err("QR login failed or expired"))
        };
        let wait = tokio::time::timeout(Duration::from_secs(300), scan);
        tokio::pin!(wait);
        let info = loop {
            tokio::select! {
                result = &mut wait => break result.map_err(|_| pyo3::exceptions::PyTimeoutError::new_err("QR login timeout"))??,
                _ = tokio::time::sleep(Duration::from_millis(250)) => {
                    if is_cancelled()? {return Err(PyRuntimeError::new_err("Login cancelled"));}
                }
            }
        };
        if is_cancelled()? {
            return Err(PyRuntimeError::new_err("Login cancelled"));
        }
        credential::save_login_info(cookies, &info)
            .await
            .map_err(credential_error)
    })
}

pyo3::create_exception!(mcsr_uploader, LoginInvalid, PyRuntimeError);

fn credential_error(error: biliup::error::Kind) -> PyErr {
    use biliup::error::Kind;
    let reason = match error {
        Kind::IO(e) => format!("无法读写 cookies.json ({:?})", e.kind()),
        Kind::SerdeJson(e) => format!("cookies.json 格式不兼容，行 {} 列 {}", e.line(), e.column()),
        Kind::Reqwest(e) if e.is_timeout() => "登录服务请求超时".into(),
        Kind::Reqwest(e) if e.is_connect() => "无法连接登录服务，请检查网络和 TLS".into(),
        Kind::Reqwest(e) if e.is_decode() => "登录服务返回了无法解析的数据".into(),
        Kind::Reqwest(e) => format!("登录请求失败，HTTP {:?}", e.status().map(|s| s.as_u16())),
        Kind::Custom(msg) => {
            for (prefix, stage) in [
                ("credential validation failed with Bilibili code ", "校验"),
                ("credential refresh failed with Bilibili code ", "刷新"),
            ] {
                if let Some(code) = msg.strip_prefix(prefix).and_then(|v| v.parse::<i32>().ok()) {
                    if code == 61000 {
                        return LoginInvalid::new_err(
                            "B站登录状态无效（61000），请重新启动剪辑服务并扫码登录",
                        );
                    }
                    return PyRuntimeError::new_err(format!("B站登录{stage}失败，错误码 {code}"));
                }
            }
            if msg == "未知平台" {
                "不支持的登录平台".into()
            } else {
                "无法加载登录凭据，请检查 Cookie 格式".into()
            }
        }
        _ => "登录凭据处理失败".into(),
    };
    PyRuntimeError::new_err(reason)
}

/// Read-only token check. True means that the server requests renewal.
#[pyfunction]
fn needs_refresh(py: Python<'_>, cookies: PathBuf) -> PyResult<bool> {
    run(py, async move {
        let bili = credential::bilibili_from_cookies(cookies, None).map_err(credential_error)?;
        tokio::time::timeout(
            Duration::from_secs(15),
            Credential::new(None).validate_tokens(&bili.login_info),
        )
        .await
        .map_err(|_| PyRuntimeError::new_err("登录校验超时"))?
        .map_err(credential_error)
    })
}

fn metadata(title: String, desc: String, tag: String) -> PyResult<Studio> {
    serde_json::from_value(json!({"title":title,"desc":desc,"tag":tag,"copyright":1,"tid":17}))
        .map_err(|e| PyRuntimeError::new_err(e.to_string()))
}

fn ids(data: Value) -> PyResult<(String, String)> {
    match (data["aid"].as_u64(), data["bvid"].as_str()) {
        (Some(a), Some(b)) if a > 0 && b.starts_with("BV") && b.len() > 2 => {
            Ok((a.to_string(), b.to_owned()))
        }
        _ => Err(PyRuntimeError::new_err(
            "Missing submission IDs. Check Bilibili before retrying.",
        )),
    }
}

#[pyfunction]
fn upload(
    py: Python<'_>,
    cookies: PathBuf,
    video: PathBuf,
    title: String,
    desc: String,
    tag: String,
    cover: Option<PathBuf>,
) -> PyResult<(String, String)> {
    run(py, async move {
        let mut studio = metadata(title, desc, tag)?;
        let file = VideoFile::new(&video)?;
        let bili = credential::login_by_cookies(cookies, None)
            .await
            .map_err(credential_error)?;
        if let Some(path) = cover {
            studio.cover = bili
                .cover_up(&std::fs::read(path)?)
                .await
                .map_err(|_| PyRuntimeError::new_err("Cover upload failed"))?;
        }
        let client = StatelessClient::default();
        let line = Probe::probe(&client.client).await.unwrap_or_default();
        let parcel = line
            .pre_upload(&bili, file)
            .await
            .map_err(|_| PyRuntimeError::new_err("Pre-upload failed"))?;
        let entry = parcel
            .upload(client, 3, |chunks| {
                chunks.map(|chunk| {
                    let bytes = chunk?;
                    let len = bytes.len();
                    Ok((bytes, len))
                })
            })
            .await
            .map_err(|_| PyRuntimeError::new_err("Video upload failed"))?;
        studio.videos = vec![entry];
        let result = bili
            .submit_by_app(&studio, None)
            .await
            .map_err(|e| PyRuntimeError::new_err(format!("Submission failed: {e}")))?;
        if result.code != 0 {
            return Err(PyRuntimeError::new_err(format!(
                "Submission rejected: {}",
                result.code
            )));
        }
        ids(result.data.unwrap_or_default())
    })
}

#[pymodule]
fn mcsr_uploader(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("LoginInvalid", m.py().get_type::<LoginInvalid>())?;
    m.add_function(wrap_pyfunction!(needs_refresh, m)?)?;
    m.add_function(wrap_pyfunction!(login, m)?)?;
    m.add_function(wrap_pyfunction!(upload, m)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn submission() {
        let studio = metadata("标题".into(), "简介".into(), "a,b".into()).unwrap();
        assert_eq!((studio.copyright, studio.tid), (1, 17));
        assert_eq!(studio.tag, "a,b");
        assert_eq!(
            ids(json!({"aid":123,"bvid":"BV1234567890"})).unwrap(),
            ("123".into(), "BV1234567890".into())
        );
        assert!(ids(json!({"aid":123})).is_err());
        assert!(ids(Value::Null).is_err());
    }

    #[test]
    fn image() {
        assert!(
            qr_png("https://example.com/")
                .unwrap()
                .starts_with(b"\x89PNG\r\n\x1a\n")
        );
    }
}
