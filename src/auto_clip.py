import logging
import threading
import time
from pathlib import Path

import signals
from task_manager import task_manager
from apscheduler.events import EVENT_JOB_ERROR

from ffmpeg_service import ffmpeg_service
from config import config
from draftout.clip import clip_match as clip_draftout
from draftout.draftout_service import DraftoutService
from draftout.video_info_generator import VideoInfoGenerator as DraftoutVideoInfoGenerator
from bili_login import login
from bilibili_uploader import bili_uploader
from obs_controller import OBSController
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.base import STATE_RUNNING, STATE_PAUSED


from ranked.clip import death_clip_events, clip_deaths, clip_match
from rsg.clip import clip_run
from ranked.video_info_generator import VideoInfoGenerator as RankedVideoInfoGenerator
from ranked.ranked_service import RankedService, MatchInfo
from rsg.video_info_generator import VideoInfoGenerator as RsgVideoInfoGenerator
from rsg.paceman_service import PacemanService
from rsg.rsg_pb import RsgPb
from logger import setup_logger

logger = setup_logger(__name__)
setup_logger('apscheduler', logging.WARNING)


class AutoClip:
    def listener(self, event):
        if event.exception:
            logger.error("Job %s failed: %s\n%s", event.job_id, event.exception, event.traceback)

    def on_obs_disconnect(self, obsws):
        if self.is_running:
            logger.warning("OBS disconnected. Stopping job execution!")
            self.background_scheduler.pause()
            with self.lock:
                if self.phase == "running":
                    self.phase = "error"
            signals.obs_disconnected.send()

    def __init__(self):
        self.lock = threading.RLock()
        self.phase = "stopped"
        self.closing = False
        self.service_thread = None
        self.background_scheduler = BackgroundScheduler()
        self.background_scheduler.add_listener(self.listener, EVENT_JOB_ERROR)

        # 全局变量：一定创建实例，创建实例和检查环境逻辑分离，根据config中的配置决定是否启用
        # 局部变量：不一定创建实例，根据config中的配置决定是否创建实例，创建实例和检查环境逻辑不分离，根据实例是否为None决定是否启用
        self.obs_controller = OBSController(config.host, config.port, config.password, self.on_obs_disconnect)
        self.ranked_service = RankedService()
        self.draftout_service = DraftoutService()
        self.paceman_service = PacemanService()
        self.rsg_pb = RsgPb()

        self.background_scheduler.add_job(self._execute, args=["ranked"], trigger='interval', seconds=10, id=self._ranked_job.__name__)
        self.background_scheduler.add_job(self._execute, args=["draftout"], trigger='interval', seconds=10, id=self._draftout_job.__name__)
        self.background_scheduler.add_job(self._execute, args=["rsg"], trigger='interval', seconds=10, id=self._rsg_job.__name__)


    def _execute(self, mode):
        if self.closing:
            return
        if (mode == "ranked" and not (config.ranked_job or config.use_death_clip)
                or mode == "draftout" and not config.draftout_job
                or mode == "rsg" and not config.rsg_job):
            return
        with task_manager.track_task(mode):
            try:
                getattr(self, f"_{mode}_job")()
            except Exception as exc:
                signals.clip_failed.send(data=str(exc))
                raise

    @staticmethod
    def _wait_for_tail(end_time, extra):
        remaining = end_time + max(0, extra) - time.time()
        if remaining > 0:
            time.sleep(min(remaining, max(0, extra) + 20))

    def _rsg_job(self):
        live_run = self.paceman_service.get_latest_run()
        if live_run is None:
            return

        if live_run.is_complete_run:
            logger.info(f"Complete RSG run detected. Waiting {config.wait_for_datapack} seconds for /datapack list and /seed commands...")
            time.sleep(config.wait_for_datapack)

        # Paceman reports the last split, not the reset time. Keep the command window too.
        end_time = time.time()
        self._wait_for_tail(end_time, config.extra_seconds_rsg)
        raw_video_path = self.obs_controller.save_replay()
        if not raw_video_path:
            raise RuntimeError("OBS replay timed out")
        logger.info(f"Saved replay for world [{live_run.id}]: {raw_video_path}")

        cut_video_path = clip_run(live_run=live_run, video_path=raw_video_path, end_time=end_time)

        video_info_generator = RsgVideoInfoGenerator(
            live_run=live_run,
            video_path=cut_video_path,
            rsg_pb=self.rsg_pb,
            obs_controller=self.obs_controller,
        )
        upload_info = video_info_generator.generate()

        # 接下来是上传的逻辑
        upload = None
        if live_run.is_valid_for_upload and config.use_upload:
            upload = bili_uploader.upload(upload_info)

        if config.use_rsg_pb:
            self.rsg_pb.check_for_pb(live_run=live_run, upload=upload)

        if config.clean_raw_file:
            raw_video_path.unlink()
            logger.info(f"Raw video file deleted: {raw_video_path}")


    def _draftout_job(self):
        match = self.draftout_service.get_latest_match()
        if match is None:
            return
        self._wait_for_tail(match.completedAt / 1000, config.extra_seconds_draftout)
        raw = self.obs_controller.save_replay()
        if not raw:
            raise RuntimeError("OBS replay timed out")
        video = clip_draftout(match, raw)
        info = DraftoutVideoInfoGenerator(match, video, self.obs_controller).generate()
        self.draftout_service.processed.add(match.id)
        if config.use_upload and match.is_valid_for_upload:
            bili_uploader.upload(info)
        if config.clean_raw_file:
            raw.unlink()

    def _ranked_job(self):
        latest_match = self.ranked_service.get_latest_match()
        latest_match_data = self.ranked_service.get_latest_death_match()

        if latest_match is None and latest_match_data is None:
            return

        match_id = latest_match.id_ if latest_match is not None else latest_match_data.id_
        ends = [latest_match.date] if latest_match is not None else []
        if latest_match_data is not None:
            ends.extend(end for _, end in death_clip_events(latest_match_data))
        if ends:
            self._wait_for_tail(max(ends), config.extra_seconds_ranked)
        raw_video_path = self.obs_controller.save_replay()
        if not raw_video_path:
            raise RuntimeError("OBS replay timed out")
        logger.info(f"Saved replay for match [{match_id}]: {raw_video_path}")

        if latest_match is not None:
            self.ranked_any(match_info=latest_match, raw_video_path=raw_video_path)

        if latest_match_data is not None:
            clip_deaths(match_data=latest_match_data, video_path=raw_video_path)

            # 不上传

        if config.clean_raw_file:
            raw_video_path.unlink()
            logger.info(f"Raw video file deleted: {raw_video_path}")

    def ranked_any(self, match_info: MatchInfo, raw_video_path: Path):
        cut_video_path = clip_match(match_info=match_info, video_path=raw_video_path)
        match_data = self.ranked_service.get_match_data(match_info.id_)
        user_data = self.ranked_service.get_user_data()
        video_info_generator = RankedVideoInfoGenerator(
            match_data=match_data,
            match_info=match_info,
            user_data=user_data,
            video_path=cut_video_path,
            obs_controller=self.obs_controller,
        )
        upload_info = video_info_generator.generate()
        if match_info.is_valid_for_upload and config.use_upload:
            bili_uploader.upload(upload_info)


    def _safe_pause_job(self, job_id):
        job = self.background_scheduler.get_job(job_id)
        if job and job.next_run_time is not None:
            job.pause()

    def _safe_resume_job(self, job_id):
        job = self.background_scheduler.get_job(job_id)
        if job and job.next_run_time is None:
            job.resume()


    def start(self):
        self._transition("starting", self._start)

    def stop(self):
        self._transition("stopping", self._stop)

    def _transition(self, phase, operation):
        def worker():
            with task_manager.track_task("service"):
                try:
                    operation()
                    with self.lock:
                        self.phase = "running" if self.is_running else "stopped"
                    logger.info("Service %s", self.phase)
                except Exception as exc:
                    logger.exception("Service error")
                    try:
                        self._stop()
                    except Exception:
                        logger.exception("OBS cleanup failed")
                    with self.lock:
                        self.phase = "error"
                    signals.service_error.send(data=str(exc))

        with self.lock:
            if self.closing or login.is_busy or self.phase in ("starting", "stopping"):
                return
            if (phase == "starting") == self.is_running:
                return
            self.phase = phase
            self.service_thread = threading.Thread(target=worker, name="service", daemon=True)
            try:
                self.service_thread.start()
            except Exception:
                self.service_thread = None
                self.phase = "error"
                raise

    def _start(self):
        self.obs_controller = OBSController(config.host, config.port, config.password, self.on_obs_disconnect)
        self.obs_controller.start()
        if config.ranked_job or config.use_death_clip:
            config.player.uuid = RankedService.get_uuid(config.player.name)
        else:
            config.player.uuid = RankedService.get_uuid_mojang(config.player.name)
        if config.use_upload:
            login.check()
        ffmpeg_service.check()
        config.launch_time = time.time()

        if self.background_scheduler.state == STATE_PAUSED:
            self.background_scheduler.resume()
        elif self.background_scheduler.state != STATE_RUNNING:
            self.background_scheduler.start()


    def _stop(self):
        if self.is_running:
            self.background_scheduler.pause()

        self.obs_controller.stop()

    @property
    def is_running(self):
        # BackgroundScheduler 官方有一个 running 的 property ，判断条件是 state 不为 STOPPED
        # 而 STOPPED 只有在 未启动、shutdown、调度器内部异常 的时候才会出现
        # 不适合本项目的场景，不使用
        return self.background_scheduler.state == STATE_RUNNING

auto_clip = AutoClip()
