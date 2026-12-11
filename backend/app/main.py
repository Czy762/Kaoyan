"""FastAPI main application entry point."""
from __future__ import annotations
import asyncio
import sys
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.mongo_db import get_mongo
from app.core.config import settings
from app.infrastructure.repositories import ServiceFactories, create_services
from app.services.cache_service import cache


@asynccontextmanager
async def _legacy_lifespan(app: FastAPI):
    if not hasattr(app.state, "dependency_health"):
        app.state.dependency_health = {
            "mongodb": "unavailable",
            "milvus": "unavailable",
            "redis": "unavailable",
        }
    if not hasattr(app.state, "knowledge_count"):
        app.state.knowledge_count = 0

    if getattr(app.state, "skip_legacy_startup", False):
        yield
        return

    try:
        await cache.connect()
        pong = await cache.ping()
        app.state.dependency_health["redis"] = "ok" if pong else "unavailable"
        logger.info(f"Redis connected: {pong}")
    except Exception as e:
        app.state.dependency_health["redis"] = "unavailable"
        logger.warning(f"Redis connection failed: {e}")

    # 启动时统计考研知识库文档数，供 /health 与后台仪表盘展示
    try:
        mongo = await get_mongo().__anext__()
        app.state.knowledge_count = await mongo.knowledge_documents.count_documents({})
        logger.info(f"考研知识库文档数: {app.state.knowledge_count}")
    except Exception as e:
        app.state.knowledge_count = 0
        logger.warning(f"Failed to load knowledge count: {e}")

    # 启动时确保默认管理员存在（幂等；MongoDB 不可用时跳过）
    try:
        from datetime import datetime, timezone
        from app.core.security import get_password_hash
        mongo = await get_mongo().__anext__()
        admin_count = await mongo.users.count_documents({"role": "admin"})
        if admin_count == 0:
            admin_id = "admin-1"
            await mongo.users.update_one(
                {"id": admin_id},
                {"$setOnInsert": {
                    "id": admin_id,
                    "username": "admin",
                    "password_hash": get_password_hash("Admin@123"),
                    "role": "admin",
                    "display_name": "管理员",
                    "frozen": 0,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }},
                upsert=True,
            )
            logger.info("默认管理员账号已创建（admin / Admin@123）")
        else:
            logger.info(f"已存在 {admin_count} 个管理员账号，跳过 seed")
    except Exception as e:
        logger.warning(f"Failed to seed default admin: {e}")

    yield

    await cache.close()
    logger.info("Server shut down cleanly")


@asynccontextmanager
async def lifespan(app: FastAPI):
    injected_factories = getattr(app.state, "service_factories", None)
    has_injected_factories = injected_factories is not None
    if getattr(app.state, "skip_legacy_startup", False) and injected_factories is None:
        injected_factories = ServiceFactories(
            create_mongo=lambda _settings: None,
            create_milvus=lambda _settings: None,
            create_redis=lambda _settings: None,
        )

    services = await create_services(settings, injected_factories)
    app.state.services = services

    # 知识库健康巡检后台任务：启动 90s 后首跑，之后每 24h 一次
    import asyncio as _asyncio

    async def _kb_health_loop():
        # 注意：uvicorn 以 `main:app` 加载时本模块是顶层模块，
        # 相对导入会抛 ImportError（后台任务会静默死掉），必须用绝对路径。
        from app.services.kb_health import run_health_checks
        try:
            await _asyncio.sleep(90)
            while True:
                try:
                    result = await run_health_checks(services.mongo)
                    logger.info("[知识库巡检] overall=%s alerts=%s new=%s",
                                result["overall"], len(result["alerts"]), result["new_alerts"])
                except Exception as exc:
                    logger.warning("[知识库巡检] 失败: %s", exc)
                await _asyncio.sleep(24 * 3600)
        except _asyncio.CancelledError:
            pass

    health_task = _asyncio.create_task(_kb_health_loop())
    app.state.kb_health_task = health_task

    # 向量库启动自愈：Milvus 的 etcd/MinIO/data 三者不同步时会丢"寻址"，表现为集合消失或
    # load 卡死。向量本身可由 MongoDB 重建，所以启动后体检一次，不一致就后台补齐。
    async def _vector_self_heal():
        from app.services.vector_store import audit_and_heal_if_needed
        try:
            await _asyncio.sleep(max(settings.VECTOR_SELF_HEAL_DELAY_SECONDS, 10))
            result = await audit_and_heal_if_needed(services.mongo, reason="startup")
            logger.info("[向量库自愈] action=%s", result.get("action"))
        except _asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("[向量库自愈] 失败（不影响服务，检索走 BM25 兜底）: %s", exc)

    heal_task = None
    # 注入式工厂=测试环境，不连真实向量库，跳过
    if settings.VECTOR_SELF_HEAL and not has_injected_factories:
        heal_task = _asyncio.create_task(_vector_self_heal())
        logger.info("[向量库自愈] 已注册后台体检（延迟 %ss）",
                    settings.VECTOR_SELF_HEAL_DELAY_SECONDS)
    app.state.vector_heal_task = heal_task

    if has_injected_factories or not hasattr(app.state, "dependency_health"):
        app.state.dependency_health = await services.health()

    try:
        async with _legacy_lifespan(app):
            yield
    finally:
        for attr in ("kb_health_task", "vector_heal_task"):
            task = getattr(app.state, attr, None)
            if task:
                task.cancel()
        await services.close()


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description="基于 RAG 与多智能体的考研学习助手后端服务",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOWED_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册常见知识文档 MIME（兜底，实际由下方自定义路由统一渲染）
import mimetypes as _mime
_mime.add_type("text/markdown", ".md")
_mime.add_type("text/markdown", ".markdown")
_mime.add_type("text/plain", ".txt")


def _inline_md(s: str) -> str:
    """行内 Markdown：转义后处理 行内代码/粗体/斜体/链接。"""
    import html as _h
    import re as _re
    s = _h.escape(s)
    s = _re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = _re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = _re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    def _link(m):
        label, url = m.group(1), m.group(2)
        if url.startswith(("http://", "https://", "/", "#")):
            return f'<a href="{url}" target="_blank" rel="noopener">{label}</a>'
        return f"{label}（{url}）"
    s = _re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link, s)
    return s


def _locate_snippet(text: str, snippet: str | None):
    """在原文中定位 snippet 起始行（0-based）。返回 (start_line, line_count) 或 None。"""
    if not snippet:
        return None
    lines = text.split("\n")
    snip_lines = [ln.strip() for ln in snippet.split("\n") if ln.strip()]
    if not snip_lines:
        return None
    first = snip_lines[0]
    for idx, ln in enumerate(lines):
        if first and first in ln:
            return (idx, min(len(snip_lines), 20))
    sub = first[:12]
    if sub:
        for idx, ln in enumerate(lines):
            if sub and sub in ln:
                return (idx, min(len(snip_lines), 20))
    return None


def _render_markdown(text: str, hl_start: int | None = None, hl_count: int = 0) -> str:
    """轻量 Markdown -> HTML（标题/列表/引用/代码块/段落/表格），零依赖。

    普通行按"一行一段"渲染，使引用片段能精确定位到行并高亮（ref-line）。
    """
    import re as _re
    lines = text.split("\n")
    out: list[str] = []
    i, n = 0, len(lines)

    def in_hl(idx: int) -> bool:
        return hl_start is not None and hl_start <= idx < hl_start + max(hl_count, 1)

    def hl_cls(idx: int) -> str:
        return ' class="ref-line"' if in_hl(idx) else ""

    def flush_list(buf, ordered):
        tag = "ol" if ordered else "ul"
        out.append(f"<{tag}>")
        for idx, item in buf:
            out.append(f"<li{hl_cls(idx)}>{_inline_md(item)}</li>")
        out.append(f"</{tag}>")

    def flush_quote(buf):
        out.append("<blockquote>")
        for idx, q in buf:
            out.append(f"<p{hl_cls(idx)}>{_inline_md(q)}</p>")
        out.append("</blockquote>")

    list_buf, list_ordered = [], False
    quote_buf: list[tuple[int, str]] = []
    in_code = False
    code_buf: list[tuple[int, str]] = []
    last_plain: tuple[int, str] | None = None
    line_idx = 0

    while i < n:
        raw = lines[i]
        cur = line_idx
        i += 1
        line_idx += 1
        s = raw.strip()

        # 围栏代码块
        if s.startswith("```"):
            if in_code:
                out.append("<pre class=\"code\">")
                for idx, cl in code_buf:
                    out.append(f"<span{hl_cls(idx)}>{cl}</span>")
                out.append("</pre>")
                code_buf.clear()
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_buf.append((cur, _h_escape(raw)))
            continue

        # 空行：清空所有待刷块
        if not s:
            if list_buf:
                flush_list(list_buf, list_ordered); list_buf.clear()
            if quote_buf:
                flush_quote(quote_buf); quote_buf.clear()
            continue

        # 标题
        hm = _re.match(r"^(#{1,4})\s+(.*)$", s)
        if hm:
            if list_buf:
                flush_list(list_buf, list_ordered); list_buf.clear()
            if quote_buf:
                flush_quote(quote_buf); quote_buf.clear()
            level = len(hm.group(1))
            out.append(f"<h{level}{hl_cls(cur)}>{_inline_md(hm.group(2))}</h{level}>")
            continue

        # 引用
        if s.startswith(">"):
            if list_buf:
                flush_list(list_buf, list_ordered); list_buf.clear()
            quote_buf.append((cur, s[1:].strip()))
            continue

        # 列表
        lm = _re.match(r"^([-*+]|\d+\.)\s+(.*)$", s)
        if lm:
            if quote_buf:
                flush_quote(quote_buf); quote_buf.clear()
            ordered = lm.group(1)[-1] == "."
            if list_buf and ordered != list_ordered:
                flush_list(list_buf, list_ordered); list_buf.clear()
            list_ordered = ordered
            list_buf.append((cur, lm.group(2)))
            continue

        # 表格：上一行含 | 且当前行为分隔行
        if "|" in s and _re.match(r"^\s*\|?[\s:\-|]+\|?\s*$", s) and last_plain is not None:
            header = last_plain[1]
            cols = [c.strip() for c in header.strip("|").split("|")]
            body_rows = []
            while i < n:
                nr = lines[i].strip()
                if not nr.startswith("|") or "|" not in nr[1:]:
                    break
                cells = [c.strip() for c in nr.strip("|").split("|")]
                if len(cells) > len(cols):
                    cells = cells[:len(cols)]
                body_rows.append(cells)
                i += 1
                line_idx += 1
            t = ["<table><thead><tr>"]
            t.extend(f"<th>{_inline_md(c)}</th>" for c in cols)
            t.append("</tr></thead><tbody>")
            for row in body_rows:
                t.append("<tr>")
                t.extend(f"<td>{_inline_md(c)}</td>" for c in row)
                t.append("</tr>")
            t.append("</tbody></table>")
            out.append("".join(t))
            last_plain = None
            continue

        # 普通行：一行一段，可精确定位高亮
        if list_buf:
            flush_list(list_buf, list_ordered); list_buf.clear()
        if quote_buf:
            flush_quote(quote_buf); quote_buf.clear()
        out.append(f"<p{hl_cls(cur)}>{_inline_md(raw)}</p>")
        last_plain = (cur, raw)

    if list_buf:
        flush_list(list_buf, list_ordered)
    if quote_buf:
        flush_quote(quote_buf)
    if in_code and code_buf:
        out.append("<pre class=\"code\">")
        for idx, cl in code_buf:
            out.append(f"<span{hl_cls(idx)}>{cl}</span>")
        out.append("</pre>")
    return "".join(out)


def _h_escape(s: str) -> str:
    import html as _h
    return _h.escape(s)


def _page_html(title: str, inner: str, *, is_md: bool, hl: bool = False) -> str:
    """统一的在线预览页面骨架（md 用排版样式，txt 用等宽 pre）。"""
    style = """
  * { box-sizing: border-box; }
  body { margin: 0; background: #f5f6f8; color: #1f2329; font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; }
  .page { max-width: 860px; margin: 24px auto; background: #fff; border: 1px solid #e5e6eb; border-radius: 10px; box-shadow: 0 2px 8px rgba(0,0,0,.05); overflow: hidden; }
  .head { padding: 14px 28px; border-bottom: 1px solid #e5e6eb; background: #fafbfc; font-size: 15px; font-weight: 600; }
  .content { padding: 24px 32px 32px; line-height: 1.75; font-size: 15px; word-break: break-word; }
  .content h1 { font-size: 22px; margin: 20px 0 12px; padding-bottom: 8px; border-bottom: 1px solid #eee; }
  .content h2 { font-size: 18px; margin: 22px 0 10px; }
  .content h3, .content h4 { font-size: 16px; margin: 18px 0 8px; }
  .content p { margin: 8px 0; }
  .content ul, .content ol { margin: 8px 0; padding-left: 26px; }
  .content li { margin: 4px 0; }
  .content blockquote { margin: 12px 0; padding: 8px 16px; border-left: 4px solid #3370ff; background: #f5f7ff; color: #4e5969; border-radius: 0 6px 6px 0; }
  .content blockquote p { margin: 4px 0; }
  .content code { background: #f2f3f5; padding: 2px 6px; border-radius: 4px; font-family: Consolas, "Cascadia Code", monospace; font-size: 14px; color: #c7254e; }
  .content pre.code { background: #f6f8fa; border: 1px solid #e5e6eb; border-radius: 8px; padding: 14px 18px; overflow-x: auto; line-height: 1.6; font-size: 14px; font-family: Consolas, "Cascadia Code", monospace; white-space: pre-wrap; }
  .content a { color: #3370ff; text-decoration: none; }
  .content a:hover { text-decoration: underline; }
  .content table { border-collapse: collapse; margin: 12px 0; width: 100%; }
  .content th, .content td { border: 1px solid #e5e6eb; padding: 8px 12px; text-align: left; }
  .content th { background: #fafbfc; }
  .content hr { border: none; border-top: 1px solid #e5e6eb; margin: 20px 0; }
  pre.txt { margin: 0; padding: 24px 28px; white-space: pre-wrap; word-break: break-word; line-height: 1.8; font-size: 15px; font-family: "Cascadia Code", Consolas, "Courier New", monospace; }
  .ref-line { background: #fff3bf; box-shadow: 0 0 0 3px #fff3bf; border-radius: 3px; scroll-margin-top: 90px; }
  .ref-note { padding: 10px 28px; background: #fffbe6; border-bottom: 1px solid #ffe58f; font-size: 13px; color: #ad6800; }
""" if is_md else """
  * { box-sizing: border-box; }
  body { margin: 0; background: #f5f6f8; color: #1f2329; font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; }
  .page { max-width: 860px; margin: 24px auto; background: #fff; border: 1px solid #e5e6eb; border-radius: 10px; box-shadow: 0 2px 8px rgba(0,0,0,.05); overflow: hidden; }
  .head { padding: 14px 28px; border-bottom: 1px solid #e5e6eb; background: #fafbfc; font-size: 15px; font-weight: 600; }
  pre.txt { margin: 0; padding: 24px 28px; white-space: pre-wrap; word-break: break-word; line-height: 1.8; font-size: 15px; font-family: "Cascadia Code", Consolas, "Courier New", monospace; }
  .ref-line { background: #fff3bf; box-shadow: 0 0 0 3px #fff3bf; border-radius: 3px; scroll-margin-top: 90px; }
  .ref-note { padding: 10px 28px; background: #fffbe6; border-bottom: 1px solid #ffe58f; font-size: 13px; color: #ad6800; }
"""
    script = (
        "<script>try{var e=document.querySelector('.ref-line');if(e)e.scrollIntoView({block:'center'});}catch(err){}</script>"
        if hl else ""
    )
    note = (
        '<div class="ref-note">已定位到回答引用的内容位置</div>' if hl else ""
    )
    return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_h_escape(title)}</title>
<style>{style}</style>
</head>
<body>
<div class="page">
  <div class="head">{_h_escape(title)}</div>
  {note}
  {inner}
</div>
{script}
</body>
</html>"""


# 挂载 /uploads 静态服务，前端可通过 /uploads/knowledge/xxx.pdf 在线预览；
# .md / .txt 由服务端渲染为排版友好的 HTML，统一预览体验，不依赖浏览器插件
try:
    _uploads_root = Path(settings.UPLOAD_DIR)
    _uploads_root.mkdir(parents=True, exist_ok=True)
    _uploads_root_resolved = _uploads_root.resolve()

    @app.get("/uploads/{file_path:path}", include_in_schema=False)
    async def uploads_preview(file_path: str, request: Request):
        f = (_uploads_root_resolved / file_path).resolve()
        if not str(f).startswith(str(_uploads_root_resolved)) or not f.is_file():
            raise HTTPException(status_code=404, detail="Not Found")
        # 版权管控：user_visible=False 的文档（真题）禁止直链预览/下载；
        # 普通用户/未登录一律 404，管理员（携带有效 token）放行以便预览真题
        try:
            from app.services.knowledge_service import get_knowledge_service
            abs_posix = f.as_posix()
            root_posix = _uploads_root_resolved.as_posix()
            if abs_posix.startswith(root_posix):
                rel = abs_posix[len(root_posix):].lstrip("/")
                mongo_path = (Path(settings.UPLOAD_DIR) / rel).as_posix()
                svc = get_knowledge_service()
                if svc.db is not None:
                    d = await svc.db.knowledge_documents.find_one(
                        {"file_path": mongo_path}, {"user_visible": 1}
                    )
                    if d is not None and not d.get("user_visible", True):
                        from app.core.security import decode_access_token
                        _token = (
                            request.headers.get("Authorization", "").replace("Bearer ", "", 1)
                            or request.query_params.get("token")
                            or ""
                        )
                        _role = ""
                        if _token:
                            try:
                                _role = decode_access_token(_token).role
                            except Exception:
                                _role = ""
                        if _role != "admin":
                            raise HTTPException(status_code=404, detail="Not Found")
        except HTTPException:
            raise
        except Exception:
            pass
        suffix = f.suffix.lower()
        snippet = (request.query_params.get("snippet") or "").strip()
        if suffix in (".md", ".markdown"):
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except Exception:
                text = f.read_text(encoding="gbk", errors="replace")
            loc = _locate_snippet(text, snippet)
            hl_start, hl_count = (loc[0], loc[1]) if loc else (None, 0)
            return HTMLResponse(
                _page_html(
                    f.stem,
                    f'<div class="content">{_render_markdown(text, hl_start, hl_count)}</div>',
                    is_md=True,
                    hl=loc is not None,
                )
            )
        if suffix == ".txt":
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except Exception:
                text = f.read_text(encoding="gbk", errors="replace")
            loc = _locate_snippet(text, snippet)
            spans = []
            for idx, ln in enumerate(text.split("\n")):
                cls = ' class="ref-line"' if loc and loc[0] <= idx < loc[0] + loc[1] else ""
                spans.append(f"<span{cls}>{_h_escape(ln)}</span>\n")
            return HTMLResponse(
                _page_html(f.stem, f"<pre class=\"txt\">{''.join(spans)}</pre>", is_md=False, hl=loc is not None)
            )
        if suffix in (".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"):
            return HTMLResponse(
                _page_html(
                    f.stem,
                    '<div class="content"><p>该文件格式暂不支持在线预览。</p>'
                    '<p style="color:#86909c;font-size:13px;">普通用户无下载权限，如有需要请联系管理员获取资料。</p></div>',
                    is_md=False,
                )
            )
        return FileResponse(f)

    logger.info(f"Static files served at /uploads -> {_uploads_root}")
except Exception as _upload_mount_err:
    logger.warning(f"Failed to mount /uploads static dir: {_upload_mount_err}")


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "app": settings.APP_NAME,
        "knowledge_documents": app.state.knowledge_count,
        "dependencies": app.state.dependency_health,
        "versions": {
            "api": "2.0.0",
            "search_index": settings.SEARCH_INDEX_VERSION,
        },
    }


@app.get("/ready")
async def ready():
    dependencies = getattr(app.state, "dependency_health", {
        "mongodb": "unavailable",
        "milvus": "unavailable",
        "redis": "unavailable",
    })
    is_ready = all(state == "ok" for state in dependencies.values())
    payload = {
        "status": "ready" if is_ready else "not_ready",
        "dependencies": dependencies,
    }
    return JSONResponse(payload, status_code=200 if is_ready else 503)


def _register_routers():
    """注册所有路由模块"""
    routers = [
        ("auth",        "app.routers.auth"),
        ("admin",       "app.routers.admin"),
        ("conversation", "app.routers.conversation"),
        ("wrong-book", "app.routers.wrong_book"),
        ("study-plans", "app.routers.study_plan"),
        ("exercises", "app.routers.exercise"),
        ("quiz", "app.routers.quiz"),
        ("uploads", "app.routers.uploads"),
        ("knowledge", "app.routers.knowledge"),
        ("profiles", "app.routers.profiles"),
        ("memory", "app.routers.memory"),
        ("export", "app.routers.export"),
        ("admin-copilot", "app.routers.admin_copilot"),
    ]
    import importlib
    for name, module_path in routers:
        try:
            mod = importlib.import_module(module_path)
            if hasattr(mod, "router"):
                app.include_router(mod.router)
                logger.info(f"  {name} router registered")
        except ImportError as e:
            logger.warning(f"  {name} router skipped: {e}")


_register_routers()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)
