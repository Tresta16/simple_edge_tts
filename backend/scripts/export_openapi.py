from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT_PATH = Path(__file__).resolve().parents[2]
OPENAPI_OUTPUT_PATH = PROJECT_ROOT_PATH / "frontend" / "openapi.json"
JSON_INDENT_SIZE = 2

# 直接按文件路径执行脚本时，Python 只会把 backend/scripts 加入导入路径；
# 这里显式加入仓库根目录，确保能稳定导入 backend.app。
if str(PROJECT_ROOT_PATH) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT_PATH))

from backend.app.main import app


def export_openapi_schema(output_path: Path = OPENAPI_OUTPUT_PATH) -> None:
    """导出FastAPI OpenAPI契约到前端目录。

    参数:
        output_path: OpenAPI JSON文件输出路径。

    返回:
        None。

    可能抛出:
        OSError: 当目录创建或文件写入失败时抛出。
        TypeError: 当OpenAPI对象无法JSON序列化时抛出。
    """
    # 前端代码生成器以这个JSON为输入，所以这里保证目录存在并稳定输出格式。
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=JSON_INDENT_SIZE),
        encoding="utf-8",
    )


def main() -> None:
    """执行OpenAPI导出命令。

    参数:
        无。

    返回:
        None。

    可能抛出:
        透传 export_openapi_schema 中的文件写入和序列化异常。
    """
    export_openapi_schema()


if __name__ == "__main__":
    main()
