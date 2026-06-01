"""Policy edit routes - info tech role only."""
from fastapi import APIRouter, Depends, Request, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse

from src.ui.auth import (
    ROLE_INFO_TECH,
    get_user_role,
    require_role,
)

router = APIRouter(prefix="/ui/policies", tags=["ui"])


def _build_policy_edit_page(role: str) -> str:
    """Build policy edit page HTML with role-aware content.

    Args:
        role: The user's role.

    Returns:
        HTML string for the policy edit page.
    """
    role_notice = ""
    if role != ROLE_INFO_TECH:
        role_notice = """
        <div class="role-notice" style="background:#f8d7da; border-color:#f5c6cb; color:#721c24;">
            <strong>无权限</strong>：您没有信息科角色，无法访问策略编辑功能。
            <a href="/ui/policies/view">返回策略查看</a>
        </div>
        """
        edit_form = ""
    else:
        edit_form = """
        <div class="panel">
            <div class="panel-header">编辑策略配置</div>
            <div class="panel-body">
                <p>策略编辑表单（信息科专用）</p>
                <button class="btn" onclick="alert('请使用策略编辑表单')">编辑策略</button>
            </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>策略编辑 - CIS医嘱反压策略引擎</title>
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
            background: #fff3cd; border: 1px solid #ffc107;
            padding: 15px; border-radius: 4px; margin-bottom: 20px;
            color: #856404;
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
            text-decoration: none; font-size: 14px; border: none; cursor: pointer;
        }}
        .btn:hover {{ background: #2980b9; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>策略编辑</h1>
        <div class="subtitle">信息科专用 - 策略配置修改</div>
    </div>
    <div class="container">
        <div class="nav">
            <a href="/">仪表盘</a>
            <a href="/policies">策略配置</a>
            <a href="/audit">审计查询</a>
        </div>
        {role_notice}
        {edit_form}
    </div>
</body>
</html>"""


@router.get("/edit", response_class=HTMLResponse)
async def policy_edit_page(request: Request):
    """Policy edit page - only accessible by info tech role."""
    role = get_user_role(request)

    if role is None:
        return RedirectResponse(url="/role-error", status_code=303)

    if role != ROLE_INFO_TECH:
        return HTMLResponse(
            content=_build_policy_edit_page(role),
            status_code=200
        )

    return HTMLResponse(content=_build_policy_edit_page(role))