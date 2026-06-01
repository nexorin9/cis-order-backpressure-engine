"""Policy view routes - info tech and medical affairs roles."""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from src.ui.auth import (
    ROLE_INFO_TECH,
    ROLE_MEDICAL_AFFAIRS,
    get_user_role,
)

router = APIRouter(prefix="/ui/policies", tags=["ui"])


def _build_policy_view_page(role: str) -> str:
    """Build policy view page HTML with role-aware content.

    Args:
        role: The user's role.

    Returns:
        HTML string for the policy view page.
    """
    can_edit = role == ROLE_INFO_TECH
    edit_link = """<a href="/ui/policies/edit" class="btn">编辑策略</a>""" if can_edit else ""

    role_label = {
        ROLE_INFO_TECH: "信息科",
        ROLE_MEDICAL_AFFAIRS: "医务部",
    }.get(role, "未知")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>策略查看 - CIS医嘱反压策略引擎</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            margin: 0; padding: 0;
            background: #f5f5f5; color: #333;
        }}
        .header {{
            background: #2c3e50; color: white;
            padding: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .header h1 {{ margin: 0; font-size: 24px; }}
        .container {{
            max-width: 1200px; margin: 20px auto; padding: 0 20px;
        }}
        .nav {{
            background: white; padding: 15px; border-radius: 8px;
            margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }}
        .nav a {{
            color: #3498db; text-decoration: none; margin-right: 20px;
        }}
        .role-notice {{
            background: #d1ecf1; border: 1px solid #bee5eb;
            padding: 15px; border-radius: 4px; margin-bottom: 20px;
            color: #0c5460;
        }}
        .panel {{
            background: white; border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05); margin-bottom: 20px;
        }}
        .panel-header {{
            padding: 15px 20px; border-bottom: 1px solid #eee; font-weight: 600;
        }}
        .panel-body {{ padding: 20px; }}
        .btn {{
            display: inline-block; padding: 10px 20px;
            background: #3498db; color: white; border-radius: 4px;
            text-decoration: none; font-size: 14px;
        }}
        .btn:hover {{ background: #2980b9; }}
        table {{
            width: 100%; border-collapse: collapse;
        }}
        th, td {{
            text-align: left; padding: 12px; border-bottom: 1px solid #eee;
        }}
        th {{ background: #f8f9fa; font-weight: 600; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>策略查看</h1>
        <div class="subtitle">查看当前策略配置</div>
    </div>
    <div class="container">
        <div class="nav">
            <a href="/">仪表盘</a>
            <a href="/policies">策略配置</a>
            <a href="/audit">审计查询</a>
        </div>
        <div class="role-notice">
            当前角色：<strong>{role_label}</strong>
        </div>
        <div class="panel">
            <div class="panel-header">当前策略配置</div>
            <div class="panel-body">
                <p>策略列表（只读）</p>
                {edit_link}
            </div>
        </div>
    </div>
</body>
</html>"""


@router.get("/view", response_class=HTMLResponse)
async def policy_view_page(request: Request):
    """Policy view page - accessible by info tech and medical affairs roles."""
    role = get_user_role(request)

    if role is None:
        return RedirectResponse(url="/role-error", status_code=303)

    if role not in {ROLE_INFO_TECH, ROLE_MEDICAL_AFFAIRS}:
        return RedirectResponse(url="/role-error", status_code=303)

    return HTMLResponse(content=_build_policy_view_page(role))


@router.get("", response_class=HTMLResponse)
async def policies_page(request: Request):
    """Policies main page - redirect to view or edit based on role."""
    role = get_user_role(request)

    if role is None:
        return RedirectResponse(url="/role-error", status_code=303)

    if role == ROLE_INFO_TECH:
        return RedirectResponse(url="/ui/policies/edit", status_code=303)

    if role == ROLE_MEDICAL_AFFAIRS:
        return RedirectResponse(url="/ui/policies/view", status_code=303)

    return RedirectResponse(url="/role-error", status_code=303)