"""Capture speech segments and transcribe them on an owned worker thread."""

import logging
import math
import queue
import threading
from collections import deque

import numpy as np
import sounddevice as sd
import whisper

from ..devices.audio import default_input_device_id, input_device_info

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
CHANNELS = 1
RECORD_SECONDS = 5
BLOCK_SIZE = 1024
MODEL_NAME = "base"
MAX_AUDIO_QUEUE_SIZE = 5
MAX_RESULT_QUEUE_SIZE = 5
VAD_THRESHOLD = 0.01
VAD_SILENCE_SECONDS = 0.6
VAD_MIN_SPEECH_SECONDS = 0.25
VAD_PRE_ROLL_SECONDS = 0.3


class WhisperAudioManager:
    """Capture bounded speech segments and own a transcription worker."""

    def __init__(
        self,
        device_id: int | None,
        model_name: str = MODEL_NAME,
        sample_rate: int = SAMPLE_RATE,
        channels: int = CHANNELS,
        record_seconds: float = RECORD_SECONDS,
        block_size: int = BLOCK_SIZE,
        language: str = "ko",
        dtype: str = "float32",
        vad_threshold: float = VAD_THRESHOLD,
        vad_silence_seconds: float = VAD_SILENCE_SECONDS,
        vad_min_speech_seconds: float = VAD_MIN_SPEECH_SECONDS,
        vad_pre_roll_seconds: float = VAD_PRE_ROLL_SECONDS,
    ) -> None:
        self.__device_id = device_id
        self.__whisper_model: whisper.Whisper | None = None
        self.__model_name = model_name
        self.__sample_rate = sample_rate
        self.__channels = channels
        self.__record_seconds = record_seconds
        self.__block_size = block_size
        self.__language = language
        self.__dtype = dtype
        self.__vad_threshold = float(vad_threshold)
        self.__vad_silence_seconds = float(vad_silence_seconds)
        self.__vad_min_speech_seconds = float(vad_min_speech_seconds)
        self.__vad_pre_roll_seconds = float(vad_pre_roll_seconds)

        if self.__vad_threshold <= 0:
            raise ValueError("vad_threshold는 0보다 커야 합니다")
        if self.__vad_silence_seconds <= 0:
            raise ValueError("vad_silence_seconds는 0보다 커야 합니다")
        if self.__vad_min_speech_seconds < 0:
            raise ValueError("vad_min_speech_seconds는 0 이상이어야 합니다")
        if self.__vad_pre_roll_seconds < 0:
            raise ValueError("vad_pre_roll_seconds는 0 이상이어야 합니다")

        self.__stream: sd.InputStream | None = None
        self.__is_running = False
        # Keep enough audio while Whisper is transcribing the previous segment.
        blocks_per_recording = math.ceil(
            self.__sample_rate * self.__record_seconds / self.__block_size
        )
        self.__audio_queue: queue.Queue[np.ndarray] = queue.Queue(
            maxsize=max(MAX_AUDIO_QUEUE_SIZE, blocks_per_recording * 2)
        )

        self.__result_queue: queue.Queue[str] = queue.Queue(
            maxsize=MAX_RESULT_QUEUE_SIZE
        )
        self.__worker_thread: threading.Thread | None = None
        self.__stop_event = threading.Event()

    def validate_input_device(self, device_id: int) -> None:
        try:
            device_info = input_device_info(device_id)
            if self.__channels > device_info.channels:
                raise ValueError(
                    f"요청한 채널 수는 {self.__channels}개이지만, "
                    f"장치가 지원하는 최대 입력 채널 수는 "
                    f"{device_info.channels}개입니다."
                )
            sd.check_input_settings(
                device=device_id,
                samplerate=self.__sample_rate,
                channels=self.__channels,
                dtype=self.__dtype,
            )
            logger.debug("Validated microphone %s", device_id)
        except sd.PortAudioError as error:
            raise RuntimeError(
                f"입력 장치 설정을 사용할 수 없습니다: {error}"
            ) from error

    def create_stream(self) -> None:
        if self.__device_id is None:
            self.__device_id = default_input_device_id()
        if self.__stream is not None:
            raise RuntimeError("입력 스트림이 이미 생성되어 있습니다")
        self.validate_input_device(self.__device_id)
        self.__stream = sd.InputStream(
            device=self.__device_id,
            samplerate=self.__sample_rate,
            channels=self.__channels,
            dtype=self.__dtype,
            blocksize=self.__block_size,
            callback=self._audio_callback,
        )
        logger.debug("Created microphone stream for device %s", self.__device_id)

    def start_stream(self) -> None:
        if self.__stream is None:
            self.create_stream()
        if self.__stream.active:
            return
        self.__stream.start()
        self.__is_running = True
        logger.debug("마이크 입력 스트림을 시작했습니다")

    def stop_stream(self) -> None:
        if self.__stream is None:
            return

        if self.__stream.active and self.__is_running:
            self.__stream.stop()
            self.__is_running = False
        logger.debug("마이크 입력 스트림을 중지했습니다.")

    def close_stream(self) -> None:
        if self.__stream is None:
            return

        try:
            if self.__stream.active:
                self.__stream.stop()
        finally:
            self.__stream.close()
            self.__stream = None
            self.__is_running = False

        logger.debug("마이크 입력 스트림을 닫았습니다.")

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info,
        status: sd.CallbackFlags,
    ) -> None:
        if status:
            logger.debug(f"\n오디오 상태: {status}")
        try:
            self.__audio_queue.put_nowait(indata.copy())
        except queue.Full:
            pass

    # 음성 시작을 기다리고, 발화 후 침묵이 이어지면 즉시 반환한다.
    # record_seconds는 고정 녹음 시간이 아니라 최대 발화 길이로 사용한다.
    def collect_audio(self) -> np.ndarray | None:
        max_samples = int(self.__sample_rate * self.__record_seconds)
        silence_limit_samples = int(self.__sample_rate * self.__vad_silence_seconds)
        min_speech_samples = int(self.__sample_rate * self.__vad_min_speech_seconds)
        pre_roll_block_count = max(
            1,
            math.ceil(
                self.__sample_rate * self.__vad_pre_roll_seconds / self.__block_size
            ),
        )

        pre_roll: deque[np.ndarray] = deque(maxlen=pre_roll_block_count)
        collected_blocks: list[np.ndarray] = []
        collected_samples = 0
        speech_samples = 0
        silence_samples = 0
        speech_started = False

        while True:
            if self.__stop_event.is_set():
                return None
            try:
                block = self.__audio_queue.get(timeout=0.2)
            except queue.Empty:
                continue

            mono_block = (
                block[:, 0]
                if block.ndim == 2 and block.shape[1] == 1
                else np.mean(block, axis=1)
            )
            rms = float(np.sqrt(np.mean(np.square(mono_block))))
            is_speech = rms >= self.__vad_threshold

            if not speech_started:
                pre_roll.append(block)
                if not is_speech:
                    continue

                speech_started = True
                collected_blocks.extend(pre_roll)
                collected_samples = sum(
                    saved_block.shape[0] for saved_block in collected_blocks
                )
                speech_samples = block.shape[0]
                logger.debug(f"음성 감지: RMS={rms:.5f}")
                continue

            collected_blocks.append(block)
            block_samples = block.shape[0]
            collected_samples += block_samples

            if is_speech:
                speech_samples += block_samples
                silence_samples = 0
            else:
                silence_samples += block_samples

            enough_speech = speech_samples >= min_speech_samples
            end_of_speech = silence_samples >= silence_limit_samples

            if enough_speech and end_of_speech:
                logger.debug(
                    "발화 종료 감지: "
                    f"{collected_samples / self.__sample_rate:.2f}초 수집"
                )
                break

            if collected_samples >= max_samples:
                logger.debug(f"최대 발화 시간 도달: {self.__record_seconds:.2f}초")
                break

        if not collected_blocks or not speech_started:
            return None

        audio = np.concatenate(
            collected_blocks,
            axis=0,
        )
        audio = audio[:max_samples]
        if audio.shape[1] == 1:
            audio = audio[:, 0]
        return audio.astype(np.float32, copy=False)

    def load_model(self) -> None:
        if self.__whisper_model is not None:
            logger.debug("Whisper model already loaded")
            return
        self.__whisper_model = whisper.load_model(name=self.__model_name, device="cpu")

    def transcribe_audio(
        self,
        audio: np.ndarray,
    ) -> str:
        if self.__whisper_model is None:
            self.load_model()
        if not isinstance(audio, np.ndarray):
            raise TypeError("audio 는 numpy.ndarray여야 합니다")
        if audio.ndim != 1:
            raise ValueError(
                f"Whisper 입력은 1차원이어야 합니다. 현재 shape: {audio.shape}"
            )
        audio = audio.astype(
            np.float32,
            copy=False,
        )
        result = self.__whisper_model.transcribe(
            audio=audio, language=self.__language, task="transcribe", fp16=False
        )
        return result["text"].strip()

    def _worker(self) -> None:
        logger.debug("start Audio worker")
        while not self.__stop_event.is_set():
            try:
                audio = self.collect_audio()
                if audio is None:
                    break
                rms = float(np.sqrt(np.mean(np.square(audio))))
                peak = float(np.max(np.abs(audio)))
                logger.debug(
                    f"오디오 수집 완료: {len(audio) / self.__sample_rate:.1f}초, "
                    f"RMS={rms:.6f}, peak={peak:.6f}"
                )
                text = self.transcribe_audio(audio)
                if not text:
                    logger.debug("Whisper 결과가 비어 있습니다.")
                    continue
                logger.debug(f"Whisper 인식 결과: {text}")
                self._put_latest_result(text)
            except Exception:
                if self.__stop_event.is_set():
                    break
                logger.exception("Audio processing failed")
        logger.debug("Audio worker 를 종료했습니다")

    def _put_latest_result(
        self,
        text: str,
    ) -> None:
        try:
            self.__result_queue.put_nowait(text)
        except queue.Full:
            try:
                self.__result_queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self.__result_queue.put_nowait(text)
            except queue.Full:
                pass

    def start_worker(self) -> None:
        if self.__worker_thread is not None and self.__worker_thread.is_alive():
            return
        if self.__whisper_model is None:
            self.load_model()
        self.__stop_event.clear()
        self.__worker_thread = threading.Thread(
            target=self._worker,
            name="WhisperAudioWorker",
            # The owning Qt worker joins this thread before releasing the model.
            daemon=True,
        )
        self.__worker_thread.start()

    def stop_worker(self) -> None:
        self.__stop_event.set()
        if self.__worker_thread is not None and self.__worker_thread.is_alive():
            self.__worker_thread.join()
        self.__worker_thread = None

    def get_transcribed_text(
        self,
        timeout: float | None = None,
    ) -> str | None:
        try:
            return self.__result_queue.get(timeout=timeout)

        except queue.Empty:
            return None

    @staticmethod
    def _clear_queue(
        target_queue: queue.Queue,
    ) -> None:
        while True:
            try:
                target_queue.get_nowait()
            except queue.Empty:
                break

    def start(self) -> None:
        self.start_stream()
        self.start_worker()

    def close(self) -> None:
        # 새 오디오 유입을 먼저 중단하고 worker의 대기를 해제한다.
        try:
            self.stop_stream()
        finally:
            try:
                self.stop_worker()
            finally:
                try:
                    self.close_stream()
                finally:
                    self._clear_queue(self.__audio_queue)
                    self._clear_queue(self.__result_queue)
