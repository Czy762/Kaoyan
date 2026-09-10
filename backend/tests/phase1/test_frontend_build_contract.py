"""Contract tests for the reproducible frontend container build."""
from pathlib import Path


def _builder_instructions() -> list[str]:
    dockerfile = Path(__file__).resolve().parents[3] / "Dockerfile.frontend"
    instructions = []
    in_builder = False
    for raw_line in dockerfile.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.upper().startswith("FROM "):
            if in_builder:
                break
            in_builder = " AS BUILDER" in line.upper()
        if in_builder:
            instructions.append(line)
    return instructions


def test_frontend_builder_uses_the_pnpm_lockfile_contract():
    """The image must install exactly the same dependency graph as local pnpm."""
    instructions = _builder_instructions()

    assert "RUN corepack enable" in instructions
    assert (
        "COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./"
        in instructions
    )
    assert "RUN pnpm install --frozen-lockfile --ignore-scripts" in instructions
    assert "COPY frontend/ ." in instructions
    assert "RUN pnpm run build" in instructions
    assert not any(instruction.lower().startswith("run npm") for instruction in instructions)
