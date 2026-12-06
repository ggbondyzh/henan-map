#!/usr/bin/env pwsh
# 河南文化分区 2D 模型 —— GitHub Pages 部署
#
# 路线 A（SSH 公钥）：不传令牌，用 ~/.ssh/henan_deploy_ed25519 推送，用户自行点一次 Pages 设置
#   pwsh -File deploy_github.ps1 -Repo henan-map -User <github用户名>
# 路线 B（API 令牌）：环境变量 GITHUB_TOKEN 已注入时，自动建仓 + 开 Pages + 绑域名
#   pwsh -File deploy_github.ps1 -Repo henan-map -User <github用户名> -Domain your.site
param(
  [Parameter(Mandatory=$true)][string]$Repo,
  [string]$User = "",
  [string]$Domain = "",
  [string]$Branch = "main"
)
$ErrorActionPreference = 'Stop'
$WS = Split-Path -Parent $MyInvocation.MyCommand.Path
$SITE = Join-Path $WS 'site'
$KEY = Join-Path $HOME '.ssh\henan_deploy_ed25519'
$TOKEN = $env:GITHUB_TOKEN

function Say($m) { Write-Host $m -ForegroundColor Cyan }

# 原生命令（ssh/git）的 stderr 输出在 PS 5.1 下会被当成终止性错误，这里统一降级处理
function Run-Native([scriptblock]$sb) {
  $prev = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try { & $sb } finally { $ErrorActionPreference = $prev }
}

if (-not $User) { $User = (git config --global user.name) }
Say "仓库 = $User/$Repo  分支 = $Branch"
if ($Domain) { Say "自定义域名 = $Domain" }

Say "[1/6] 检查 github 连通性 ..."
try { (Invoke-WebRequest -Uri 'https://api.github.com' -Method Get -TimeoutSec 15 -UseBasicParsing -Headers @{'User-Agent'='deploy'}) | Out-Null }
catch { Write-Error "github 不可达：$($_.Exception.Message)（Watt Toolkit 是否开启？）" }

# ---------- 工作目录：仓库根 = 站点根 ----------
$work = Join-Path $WS 'gh_work'
if (Test-Path $work) { Remove-Item $work -Recurse -Force }
New-Item -ItemType Directory -Force -Path $work | Out-Null

# 先建 git 仓库并把远端历史拉下来（若有），再覆盖文件，保证推送是快进而非强推
Push-Location $work
Run-Native { & git init -q -b $Branch }
& git config user.name 'Yezi'
& git config user.email '2768780032@qq.com'
& git config core.autocrlf false

$SSHCMD = "ssh -p 443 -o HostName=ssh.github.com -i `"$KEY`" -o StrictHostKeyChecking=accept-new -o IdentitiesOnly=yes -o BatchMode=yes"
$env:GIT_SSH_COMMAND = $SSHCMD
# 注意：全局配置里有 url.https://github.com/.insteadOf = git@github.com:，
#       会把 SSH 远程改写成 HTTPS（而本机 github.com 的 DNS 不可达）。
#       这里用 ssh:// 完整 URL 形式，绕过该改写规则，直连 ssh.github.com:443。
Run-Native { & git remote add origin "ssh://git@ssh.github.com:443/$User/$Repo.git" }
Run-Native { & git fetch origin $Branch }
if ($LASTEXITCODE -eq 0) {
  Run-Native { & git reset --hard "origin/$Branch" }
  Run-Native { & git clean -fd }
  Say "    已基于远端 $Branch 历史继续"
} else {
  Say "    远端尚无 $Branch，将创建新分支"
}

Copy-Item (Join-Path $SITE '*') $work -Recurse -Force
New-Item -ItemType Directory -Force -Path (Join-Path $work 'src') | Out-Null
foreach ($f in @('build_model.py','model_simple.html','henan_full.json','deploy_github.ps1')) {
  $p = Join-Path $WS $f
  if (Test-Path $p) { Copy-Item $p (Join-Path $work 'src') -Force }
}
$readme = Join-Path $WS 'README.md'
if (Test-Path $readme) { Copy-Item $readme $work -Force }
[System.IO.File]::WriteAllText((Join-Path $work '.nojekyll'), '')
[System.IO.File]::WriteAllText((Join-Path $work '.gitignore'), "gh_work/`r`n.DS_Store")
if ($Domain) {
  [System.IO.File]::WriteAllText((Join-Path $work 'CNAME'), $Domain, (New-Object System.Text.UTF8Encoding $false))
  Say "CNAME 已写入：$Domain"
}
Say "[2/6] 工作目录就绪"

# ---------- git 提交 ----------
Run-Native { & git add -A }
Run-Native { & git commit -q -m "河南省文化分区 2D 模型：静态站点 + 生成源码" }
Say "[3/6] 已提交"

$api = "https://api.github.com"
$hdr = @{ 'User-Agent' = 'henan-deploy'; 'Accept' = 'application/vnd.github+json' }

if ($TOKEN) {
  # ---------- 路线 B：API 建仓 + 令牌推送 ----------
  Say "[4/6] 用 API 创建仓库 ..."
  $hdr['Authorization'] = "Bearer $TOKEN"
  $body = @{ name = $Repo; description = '河南省地级行政区划 2D 模型 · 中原文化五大子文化区'; private = $false; auto_init = $false } | ConvertTo-Json
  try {
    $r = Invoke-RestMethod -Uri "$api/user/repos" -Method Post -Headers $hdr -Body $body -ContentType 'application/json' -TimeoutSec 30
    Say "    仓库已创建：$($r.html_url)"
  } catch {
    if ($_.Exception.Message -match 'already exists') { Say "    仓库已存在，继续使用" }
    else { Write-Error "创建仓库失败：$($_.Exception.Message)" }
  }
  $b64 = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("x-access-token:$TOKEN"))
  Run-Native { & git remote remove origin 2>&1 | Out-Null }
  Run-Native { & git -c "http.extraheader=Authorization: Basic $b64" push -u origin $Branch }
  if ($LASTEXITCODE -ne 0) { Pop-Location; Write-Error "推送失败" }

  Say "[5/6] 开启 GitHub Pages ..."
  $pagesBody = @{ source = @{ branch = $Branch; path = '/' } } | ConvertTo-Json
  try {
    Invoke-RestMethod -Uri "$api/repos/$User/$Repo/pages" -Method Post -Headers $hdr -Body $pagesBody -ContentType 'application/json' -TimeoutSec 30 | Out-Null
    Say "    Pages 已开启（$Branch / root）"
  } catch {
    if ($_.Exception.Message -match 'already exists') { Say "    Pages 已开启，跳过" }
    else { Say "    开启 Pages 失败：$($_.Exception.Message)（可在网页端手动开启）" }
  }
  if ($Domain) {
    Say "[6/6] 绑定自定义域名 $Domain ..."
    try {
      Invoke-RestMethod -Uri "$api/repos/$User/$Repo/pages" -Method Put -Headers $hdr -Body (@{ cname = $Domain; https_enforced = $true } | ConvertTo-Json) -ContentType 'application/json' -TimeoutSec 30 | Out-Null
      Say "    域名已绑定，等待 DNS 生效与证书签发"
    } catch { Say "    绑定域名失败：$($_.Exception.Message)" }
  } else { Say "[6/6] 跳过自定义域名绑定" }
} else {
  # ---------- 路线 A：SSH 推送 ----------
  # 注：Watt Toolkit 会把 github.com:22 / :443 都劫持到本地中继，导致公钥认证失败；
  #     改走 ssh.github.com:443 直连真实 GitHub 服务器（用 HostName 覆盖，不动全局 ssh 配置）
  Say "[4/6] SSH 认证检查 (ssh.github.com:443) ..."
  Run-Native { & ssh -p 443 -o HostName=ssh.github.com -i $KEY -o StrictHostKeyChecking=accept-new -o BatchMode=yes -o IdentitiesOnly=yes -T git@github.com 2>&1 | ForEach-Object { Say "    $_" } }
  Say "[5/6] 推送到 $User/$Repo ..."
  Run-Native { & git push -u origin $Branch }
  if ($LASTEXITCODE -ne 0) { Pop-Location; Write-Error "推送失败：确认仓库已创建、公钥已加入账号" }
  Say "[6/6] 推送完成（Pages 需在网页端点一次）"
}
Pop-Location

Say ""
Say "== 部署结束 =="
Say "仓库：https://github.com/$User/$Repo"
Say "站点：https://$User.github.io/$Repo/"
if (-not $TOKEN) {
  Say "还差一步（网页端点一下）："
  Say "  仓库 Settings → Pages → Build and deployment → Source 选 'Deploy from a branch'"
  Say "  分支 = $Branch，目录 = (root)，保存。等 1-2 分钟即上线。"
}
if ($Domain) {
  Say "域名 DNS：加一条 CNAME 记录 -> $User.github.io"
}
