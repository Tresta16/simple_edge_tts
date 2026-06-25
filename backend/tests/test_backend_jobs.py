from __future__ import annotations

import shutil
import uuid
from collections.abc import Callable, Generator
from pathlib import Path, PurePosixPath

import anyio
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine

import backend.app.core.db as db
import backend.app.services.audio_processing as audio_processing
import backend.app.services.tts_generation as tts_generation
import backend.app.services.tts_service as tts_service
from backend.app.services.text_segmentation import convert_speed_percent_to_edge_rate
from backend.app.services.voice_catalog import VOICE_OPTIONS
from backend.app.models import TtsJob, serialize_generated_files
from backend.app.core.paths import (
    PROJECT_ROOT,
    convert_to_project_relative_path,
    resolve_project_path,
)
from backend.app.main import app
from backend.app.schemas import GeneratedFile, TtsRequest, TtsResponse


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    """创建隔离的测试客户端。

    参数:
        monkeypatch: pytest提供的替换工具，用于把应用数据库替换为内存库。

    返回:
        绑定内存SQLite数据库的FastAPI测试客户端。

    可能抛出:
        数据库建表失败或应用启动失败时会抛出对应异常。
    """
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(test_engine)
    monkeypatch.setattr(db, "engine", test_engine)

    # 使用上下文管理器可以触发FastAPI lifespan，覆盖真实请求时的启动行为。
    with TestClient(app) as test_client:
        yield test_client


def test_health_check_returns_ok(client: TestClient) -> None:
    """验证健康检查接口可用。

    参数:
        client: 隔离数据库的测试客户端。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_tts_jobs_returns_collection(client: TestClient) -> None:
    """验证TTS历史列表接口返回集合结构。

    参数:
        client: 隔离数据库的测试客户端。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    response = client.get("/api/v1/tts/jobs")

    assert response.status_code == 200
    payload = response.json()
    assert "data" in payload
    assert "count" in payload
    assert isinstance(payload["data"], list)
    assert isinstance(payload["count"], int)


def test_extract_text_from_txt_upload_returns_content(client: TestClient) -> None:
    """验证上传TXT文件后可以提取文本。

    参数:
        client: 隔离数据库的测试客户端。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    response = client.post(
        "/api/v1/files/extract-text",
        files={"file": ("sample.txt", "你好，文件上传测试".encode("utf-8"), "text/plain")},
    )

    assert response.status_code == 200
    assert response.json() == {"text": "你好，文件上传测试"}


def test_extract_text_from_unsupported_upload_returns_400(client: TestClient) -> None:
    """验证不支持的上传文件格式会返回400。

    参数:
        client: 隔离数据库的测试客户端。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    response = client.post(
        "/api/v1/files/extract-text",
        files={
            "file": (
                "sample.pdf",
                b"%PDF-1.4",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert "不支持的文件格式" in response.json()["detail"]


def test_create_tts_job_persists_history(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证创建TTS任务会写入历史记录。

    参数:
        client: 隔离数据库的测试客户端。
        monkeypatch: pytest提供的替换工具，用于替换真实TTS生成流程。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """

    async def fake_generate_tts_artifacts(
        request: TtsRequest,
        progress_callback: Callable[[float, str | None], None] | None = None,
    ) -> TtsResponse:
        """返回稳定的生成结果，避免测试访问真实Edge-TTS服务。

        参数:
            request: API传入的TTS请求。
            progress_callback: 服务层注入的进度回调。

        返回:
            可被服务层写入历史记录的TTS响应。

        可能抛出:
            该测试替身不会主动抛出异常。
        """
        if progress_callback is not None:
            progress_callback(0.5, "测试进度")

        return TtsResponse(
            message="生成完成",
            session_id="test-session",
            output_dir="outputs/test-session",
            text_length=len(request.text),
            segment_count=1,
            audio_count=1,
            total_duration_seconds=1.5,
            files=[
                GeneratedFile(
                    label="完整音频",
                    filename="complete.mp3",
                    path="outputs/test-session/complete.mp3",
                    url="/api/v1/files/test-session/complete.mp3",
                )
            ],
            failed_segments=[],
        )

    monkeypatch.setattr(
        tts_service,
        "generate_tts_artifacts",
        fake_generate_tts_artifacts,
    )

    create_response = client.post(
        "/api/v1/tts/jobs",
        json={
            "text": "你好，测试任务",
            "voice_choice": next(iter(VOICE_OPTIONS)),
            "speed_percent": 100,
        },
    )
    list_response = client.get("/api/v1/tts/jobs")

    assert create_response.status_code == 200
    created_job = create_response.json()
    assert created_job["status"] == "running"
    assert created_job["text_length"] == 7
    assert created_job["progress_percent"] == 0
    assert created_job["progress_message"] == "任务已创建，等待开始生成"

    assert list_response.status_code == 200
    jobs = list_response.json()
    assert jobs["count"] == 1
    assert jobs["data"][0]["id"] == created_job["id"]
    assert jobs["data"][0]["status"] == "succeeded"
    assert jobs["data"][0]["progress_percent"] == 100
    assert jobs["data"][0]["progress_message"] == "生成完成"
    assert_project_relative_path(jobs["data"][0]["output_dir"])
    assert_project_relative_path(jobs["data"][0]["generated_files"][0]["path"])
    assert jobs["data"][0]["generated_files"][0]["url"].startswith("/api/v1/files/")


def test_project_paths_reject_unsafe_paths() -> None:
    """验证项目路径工具会拒绝不安全路径。

    参数:
        无。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    with pytest.raises(ValueError, match="相对路径"):
        resolve_project_path(PROJECT_ROOT)

    with pytest.raises(ValueError, match="上级目录"):
        resolve_project_path("../outside")

    with pytest.raises(ValueError, match="不能为空"):
        resolve_project_path("")


def test_project_paths_convert_absolute_path_to_relative_path() -> None:
    """验证项目内绝对路径会转换为项目相对路径。

    参数:
        无。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    absolute_path = PROJECT_ROOT / "outputs" / "test-session" / "complete.mp3"

    relative_path = convert_to_project_relative_path(absolute_path)

    assert relative_path == "outputs/test-session/complete.mp3"
    assert_project_relative_path(relative_path)


def test_legacy_absolute_generated_file_path_can_be_downloaded(client: TestClient) -> None:
    """验证旧历史中的绝对路径仍可用于下载。

    参数:
        client: 隔离数据库的测试客户端。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    legacy_output_dir = PROJECT_ROOT / "outputs" / "pytest-legacy-history"
    legacy_audio_path = legacy_output_dir / "segment_01.mp3"
    legacy_output_dir.mkdir(parents=True, exist_ok=True)
    legacy_audio_path.write_bytes(b"fake mp3")

    try:
        job = TtsJob(
            text_preview="legacy absolute path",
            text_length=20,
            voice_choice=next(iter(VOICE_OPTIONS)),
            status="succeeded",
            output_dir=str(legacy_output_dir),
            generated_files_json=serialize_generated_files(
                [
                    GeneratedFile(
                        label="分段音频 1",
                        filename=legacy_audio_path.name,
                        path=str(legacy_audio_path),
                        url=None,
                    )
                ]
            ),
            audio_count=1,
        )

        with Session(db.engine) as session:
            session.add(job)
            session.commit()
            session.refresh(job)

        detail_response = client.get(f"/api/v1/tts/jobs/{job.id}")
        download_response = client.get(f"/api/v1/files/{job.id}/{legacy_audio_path.name}")

        assert detail_response.status_code == 200
        detail_payload = detail_response.json()
        assert_project_relative_path(detail_payload["output_dir"])
        assert_project_relative_path(detail_payload["generated_files"][0]["path"])
        assert detail_payload["generated_files"][0]["url"].startswith("/api/v1/files/")
        assert download_response.status_code == 200
        assert download_response.content == b"fake mp3"
    finally:
        legacy_audio_path.unlink(missing_ok=True)
        legacy_output_dir.rmdir()


def test_delete_tts_job_removes_history_record(client: TestClient) -> None:
    """验证历史任务删除后会同时删除历史记录和输出目录。

    参数:
        client: 隔离数据库的测试客户端。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    output_dir = resolve_project_path("outputs/pytest-delete-single")
    output_file = output_dir / "complete_audio.mp3"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file.write_bytes(b"fake mp3")

    job = TtsJob(
        text_preview="delete me",
        text_length=9,
        voice_choice=next(iter(VOICE_OPTIONS)),
        status="succeeded",
        output_dir="outputs/pytest-delete-single",
        generated_files_json=serialize_generated_files(
            [
                GeneratedFile(
                    label="完整音频",
                    filename=output_file.name,
                    path="outputs/pytest-delete-single/complete_audio.mp3",
                    url=None,
                )
            ]
        ),
    )

    try:
        with Session(db.engine) as session:
            session.add(job)
            session.commit()
            session.refresh(job)

        delete_response = client.delete(f"/api/v1/tts/jobs/{job.id}")
        detail_response = client.get(f"/api/v1/tts/jobs/{job.id}")
        list_response = client.get("/api/v1/tts/jobs")

        assert delete_response.status_code == 204
        assert detail_response.status_code == 404
        assert list_response.status_code == 200
        assert list_response.json()["count"] == 0
        assert not output_dir.exists()
    finally:
        shutil.rmtree(output_dir, ignore_errors=True)


def test_batch_delete_tts_jobs_removes_outputs_and_reports_skipped_jobs(
    client: TestClient,
) -> None:
    """验证批量删除会清理输出目录并报告缺失和运行中的任务。

    参数:
        client: 隔离数据库的测试客户端。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    first_output_dir = resolve_project_path("outputs/pytest-batch-delete-first")
    second_output_dir = resolve_project_path("outputs/pytest-batch-delete-second")
    first_output_dir.mkdir(parents=True, exist_ok=True)
    second_output_dir.mkdir(parents=True, exist_ok=True)
    (first_output_dir / "complete_audio.mp3").write_bytes(b"first")
    (second_output_dir / "complete_audio.mp3").write_bytes(b"second")
    missing_job_id = uuid.uuid4()

    first_job = TtsJob(
        text_preview="batch first",
        text_length=11,
        voice_choice=next(iter(VOICE_OPTIONS)),
        status="succeeded",
        output_dir="outputs/pytest-batch-delete-first",
    )
    second_job = TtsJob(
        text_preview="batch second",
        text_length=12,
        voice_choice=next(iter(VOICE_OPTIONS)),
        status="failed",
        output_dir="outputs/pytest-batch-delete-second",
    )
    running_job = TtsJob(
        text_preview="batch running",
        text_length=13,
        voice_choice=next(iter(VOICE_OPTIONS)),
        status="running",
    )

    try:
        with Session(db.engine) as session:
            session.add(first_job)
            session.add(second_job)
            session.add(running_job)
            session.commit()
            session.refresh(first_job)
            session.refresh(second_job)
            session.refresh(running_job)

        response = client.post(
            "/api/v1/tts/jobs/batch-delete",
            json={
                "job_ids": [
                    str(first_job.id),
                    str(second_job.id),
                    str(running_job.id),
                    str(missing_job_id),
                ]
            },
        )

        payload = response.json()

        assert response.status_code == 200
        assert set(payload["deleted_job_ids"]) == {str(first_job.id), str(second_job.id)}
        assert payload["blocked_running_job_ids"] == [str(running_job.id)]
        assert payload["missing_job_ids"] == [str(missing_job_id)]
        assert payload["failed_job_ids"] == []
        assert "outputs/pytest-batch-delete-first" in payload["deleted_paths"]
        assert "outputs/pytest-batch-delete-second" in payload["deleted_paths"]
        assert not first_output_dir.exists()
        assert not second_output_dir.exists()
        assert client.get(f"/api/v1/tts/jobs/{first_job.id}").status_code == 404
        assert client.get(f"/api/v1/tts/jobs/{second_job.id}").status_code == 404
        assert client.get(f"/api/v1/tts/jobs/{running_job.id}").status_code == 200
    finally:
        shutil.rmtree(first_output_dir, ignore_errors=True)
        shutil.rmtree(second_output_dir, ignore_errors=True)


def test_delete_running_tts_job_is_rejected(client: TestClient) -> None:
    """验证运行中的任务不会被历史删除打断。

    参数:
        client: 隔离数据库的测试客户端。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    job = TtsJob(
        text_preview="running job",
        text_length=11,
        voice_choice=next(iter(VOICE_OPTIONS)),
        status="running",
    )

    with Session(db.engine) as session:
        session.add(job)
        session.commit()
        session.refresh(job)

    delete_response = client.delete(f"/api/v1/tts/jobs/{job.id}")
    detail_response = client.get(f"/api/v1/tts/jobs/{job.id}")

    assert delete_response.status_code == 400
    assert "运行中的任务" in delete_response.json()["detail"]
    assert detail_response.status_code == 200


def test_speed_percent_is_converted_to_edge_tts_rate() -> None:
    """验证语速百分比会转换成Edge-TTS需要的rate参数。

    参数:
        无。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    assert convert_speed_percent_to_edge_rate(100) == "+0%"
    assert convert_speed_percent_to_edge_rate(125) == "+25%"
    assert convert_speed_percent_to_edge_rate(75) == "-25%"


def test_generate_tts_artifacts_passes_speed_and_pads_audio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证生成流程会传递语速并用带留白工作文件做后续处理。

    参数:
        monkeypatch: pytest提供的替换工具，用于替换真实TTS和文件处理。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    captured_rate = ""
    captured_padded_files: list[str] = []
    captured_subtitle_files: list[str] = []
    captured_merge_files: list[str] = []
    captured_duration_files: list[str] = []
    generated_audio_files = ["outputs/test-speed/segment_01.mp3"]
    padded_audio_files = ["outputs/test-speed/_audio_work/padded_segment_01.wav"]

    async def fake_generate_audio_segments(
        segments: list[str],
        voice: str,
        rate: str,
        output_dir: str,
        progress: tts_generation.TtsProgressReporter | None = None,
    ) -> tuple[list[str], list[dict[str, str | int]]]:
        """捕获Edge-TTS生成参数，避免测试访问真实网络。

        参数:
            segments: 已分段文本。
            voice: Edge-TTS语音ID。
            rate: Edge-TTS语速参数。
            output_dir: 输出目录。
            progress: 生成进度回调。

        返回:
            稳定的音频文件列表和空失败列表。

        可能抛出:
            该测试替身不会主动抛出异常。
        """
        nonlocal captured_rate
        captured_rate = rate
        return generated_audio_files, []

    def fake_pad_audio_files(
        audio_files: list[str],
        leading_silence_ms: int,
        trailing_silence_ms: int,
    ) -> list[str]:
        """捕获需要增加留白的音频文件列表。

        参数:
            audio_files: 生成完成的分段音频文件。
            leading_silence_ms: 头部留白毫秒数。
            trailing_silence_ms: 尾部留白毫秒数。

        返回:
            None。

        可能抛出:
            该测试替身不会主动抛出异常。
        """
        captured_padded_files.extend(audio_files)
        return padded_audio_files

    def fake_generate_subtitle_file_from_audio(
        segments: list[str],
        audio_files: list[str],
        output_dir: str,
    ) -> None:
        """捕获字幕生成使用的音频文件列表。

        参数:
            segments: 已分段文本。
            audio_files: 字幕时长计算使用的音频文件。
            output_dir: 输出目录。

        返回:
            None。

        可能抛出:
            该测试替身不会主动抛出异常。
        """
        captured_subtitle_files.extend(audio_files)

    def fake_try_merge_audio_files(audio_files: list[str], output_dir: str) -> None:
        """捕获合并使用的音频文件列表。

        参数:
            audio_files: 合并阶段输入的音频文件。
            output_dir: 输出目录。

        返回:
            None。

        可能抛出:
            该测试替身不会主动抛出异常。
        """
        captured_merge_files.extend(audio_files)

    def fake_get_audio_duration(audio_file: str) -> float:
        """捕获统计总时长使用的音频文件。

        参数:
            audio_file: 需要读取时长的音频文件。

        返回:
            固定测试时长。

        可能抛出:
            该测试替身不会主动抛出异常。
        """
        captured_duration_files.append(audio_file)
        return 1.25

    monkeypatch.setattr(tts_generation, "segment_text_by_sentence", lambda text: [text])
    monkeypatch.setattr(tts_generation, "generate_audio_segments", fake_generate_audio_segments)
    monkeypatch.setattr(tts_generation, "pad_audio_files", fake_pad_audio_files)
    monkeypatch.setattr(
        tts_generation,
        "generate_subtitle_file_from_audio",
        fake_generate_subtitle_file_from_audio,
    )
    monkeypatch.setattr(tts_generation, "_try_merge_audio_files", fake_try_merge_audio_files)
    monkeypatch.setattr(tts_generation, "create_download_package", lambda **kwargs: None)
    monkeypatch.setattr(tts_generation, "get_audio_duration", fake_get_audio_duration)
    monkeypatch.setattr(tts_generation, "_prepare_output_dir", lambda output_dir: "outputs/test-speed")

    padded_audio_path = Path(padded_audio_files[0])
    padded_audio_path.parent.mkdir(parents=True, exist_ok=True)
    padded_audio_path.write_bytes(b"fake wav")

    try:
        response = anyio.run(
            tts_generation.generate_tts_artifacts,
            TtsRequest(
                text="你好，语速测试",
                voice_choice=next(iter(VOICE_OPTIONS)),
                speed_percent=125,
            )
        )

        assert captured_rate == "+25%"
        assert captured_padded_files == generated_audio_files
        assert captured_subtitle_files == padded_audio_files
        assert captured_merge_files == padded_audio_files
        assert captured_duration_files == padded_audio_files
        assert response.audio_count == 1
        assert response.files[0].path == "outputs/test-speed/segment_01.mp3"
    finally:
        shutil.rmtree("outputs/test-speed", ignore_errors=True)


def test_pad_audio_files_preserves_source_mp3(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证留白处理不会覆盖Edge-TTS生成的原始MP3。

    参数:
        tmp_path: pytest提供的临时目录。
        monkeypatch: pytest提供的替换工具，用于替换真实音频编解码。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """

    class FakeAudio:
        """用于避免测试依赖ffmpeg的轻量音频对象。"""

        def __add__(self, other: "FakeAudio") -> "FakeAudio":
            """模拟pydub的音频拼接操作。

            参数:
                other: 需要拼接的另一段音频。

            返回:
                当前测试音频对象。

            可能抛出:
                该测试替身不会主动抛出异常。
            """
            return self

        def export(self, output_path: Path, format: str) -> None:
            """模拟导出WAV工作文件。

            参数:
                output_path: 导出目标路径。
                format: 导出格式。

            返回:
                None。

            可能抛出:
                该测试替身不会主动抛出异常。
            """
            output_path.write_text(f"format={format}", encoding="utf-8")

    class FakeAudioSegment:
        """用于替换pydub.AudioSegment的测试替身。"""

        @staticmethod
        def silent(duration: int) -> FakeAudio:
            """模拟创建静音片段。

            参数:
                duration: 静音毫秒数。

            返回:
                测试音频对象。

            可能抛出:
                该测试替身不会主动抛出异常。
            """
            return FakeAudio()

        @staticmethod
        def from_file(audio_path: Path) -> FakeAudio:
            """模拟读取原始音频文件。

            参数:
                audio_path: 原始音频路径。

            返回:
                测试音频对象。

            可能抛出:
                该测试替身不会主动抛出异常。
            """
            assert audio_path.name == "segment_01.mp3"
            return FakeAudio()

    source_audio_path = tmp_path / "segment_01.mp3"
    source_audio_path.write_bytes(b"original-mp3")
    monkeypatch.setattr(audio_processing, "AudioSegment", FakeAudioSegment)

    padded_audio_files = audio_processing.pad_audio_files(
        audio_files=[str(source_audio_path)],
        leading_silence_ms=120,
        trailing_silence_ms=80,
    )

    assert source_audio_path.read_bytes() == b"original-mp3"
    assert len(padded_audio_files) == 1
    assert Path(padded_audio_files[0]).name == "padded_segment_01.wav"
    assert Path(padded_audio_files[0]).parent.name == "_audio_work"
    assert Path(padded_audio_files[0]).read_text(encoding="utf-8") == "format=wav"


def assert_project_relative_path(path_value: str) -> None:
    """断言路径值是API允许暴露的项目相对路径。

    参数:
        path_value: API响应中的路径字符串。

    返回:
        None。

    可能抛出:
        断言失败时由pytest抛出AssertionError。
    """
    assert path_value
    assert "\\" not in path_value
    assert not Path(path_value).is_absolute()
    assert ".." not in PurePosixPath(path_value).parts
