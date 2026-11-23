#!/usr/bin/env python3
from pathlib import Path
import re
import sys

root=Path(__file__).resolve().parents[1]
files={
    'window': root/'src'/'browser_window.cpp',
    'header': root/'src'/'browser_window.h',
    'main': root/'src'/'main.cpp',
    'desktop': root/'src'/'linux_desktop_integration.cpp',
    'desktop_header': root/'src'/'linux_desktop_integration.h',
    'entry': root/'resources'/'webcom.desktop',
    'cmake': root/'CMakeLists.txt',
    'install': root/'scripts'/'install-desktop.sh',
    'runtime': root/'src'/'profile_runtime.cpp',
    'smoke_runner': root/'scripts'/'test-native-acceptance.py',
    'smoke_tests': root/'scripts'/'tests'/'test_native_acceptance.py',
    'ci': root.parent/'.github'/'workflows'/'dual-platform.yml',
}
missing=[str(p.relative_to(root)) for p in files.values() if not p.is_file()]
if missing:
    print('Linux host source-preflight missing files:',file=sys.stderr)
    for item in missing: print(' - '+item,file=sys.stderr)
    sys.exit(1)
text={name:path.read_text(encoding='utf-8',errors='strict') for name,path in files.items()}
checks=[]
def require(area,token,message):
    checks.append((token in text[area],message))
def forbid(area,token,message):
    checks.append((token not in text[area],message))

def count(area,token,expected,message):
    checks.append((text[area].count(token)==expected,f'{message} (expected {expected}, found {text[area].count(token)})'))

# Runtime/recovery/onboarding lifecycle.
for token,msg in [
    ('BeginRuntimeSession','Linux normal startup must begin the shared runtime session marker'),
    ('EndRuntimeSession','Linux clean shutdown must end the shared runtime session marker'),
    ('previousRuntimeUnclean_','Linux host must retain previous-unclean state for recovery UX'),
    ('webcom:welcome','Linux host must expose the shared first-run Welcome surface'),
    ('BuildOnboardingProgress','Linux Welcome must use the shared onboarding-progress model'),
    ('webcom:recovery','Linux host must expose Recovery & Reliability'),
    ('webcom:diagnostics','Linux host must expose Diagnostics'),
    ('ReadRuntimeLogBundleText','Linux diagnostics export must use the bounded/redacted runtime log'),
    ('ReliabilityReportPrivacyText','Linux recovery export must preserve the shared privacy disclosure'),
]: require('window',token,msg)

# Bookmark and history manager parity.
for token,msg in [
    ('showBookmarkManager()','Linux host must expose the full bookmark manager'),
    ('ImportBookmarksHtml','Linux bookmark manager must support standard HTML import'),
    ('ExportBookmarksHtml','Linux bookmark manager must support standard HTML export'),
    ('MergeImportedBookmarks','Linux bookmark import must use the shared duplicate-safe merge policy'),
    ('RenameBookmarkFolderPath','Linux bookmark manager must support nested folder rename'),
    ('Remove empty folder','Linux bookmark manager must expose safe empty-folder removal'),
    ('showHistoryManager()','Linux host must expose the full history manager'),
    ('HistoryMatches','Linux history search must use the shared matcher'),
    ('DeleteHistoryMatches','Linux history manager must support delete-visible-matches'),
    ('DeleteHistoryRange','Linux history manager must support bounded time-range deletion'),
    ('DeleteHistoryHost','Linux history manager must support per-site cleanup'),
    ('Clear Recently Closed','Linux history manager must expose Recently Closed cleanup'),
    ('reopen->click()','Linux Recently Closed rows must support direct reopen'),
]: require('window',token,msg)

# Default browser and desktop handler integrity.
for token,msg in [
    ('RequestDefaultBrowser','Linux host must provide explicit default-browser setup'),
    ('QueryDefaultBrowser','Linux host must report current default-browser state'),
    ('xdg-settings','Linux default-browser integration must use the freedesktop xdg-settings boundary'),
    ('process.start(program, arguments)','Desktop integration must launch xdg-settings directly with an argument list'),
    ('webcom.desktop','Desktop integration must bind to the installed WebCom desktop entry'),
]: require('desktop',token,msg)
for token,msg in [
    ('/bin/sh','Default-browser integration must not invoke a shell'),
    ('bash -c','Default-browser integration must not build shell command strings'),
    ('system(','Default-browser integration must not call system()'),
]: forbid('desktop',token,msg)

# Desktop files may pass one or more URLs; main must consume them safely.
for token,msg in [
    ('QLockFile instanceLock','Normal Linux instances must use an ownership lock for profile data'),
    ('will not start a second profile writer','Normal Linux startup must fail closed rather than create parallel profile writers'),
    ('QLocalServer::UserAccessOption','Normal Linux instances must use a user-scoped local IPC server'),
    ('ForwardToExisting','Later normal launches must forward to the existing browser instance'),
    ('openExternalUrls','Forwarded URL launches must activate/open in the existing WebCom window'),
    ('setDesktopFileName(QStringLiteral("webcom"))','Qt desktop identity must match webcom.desktop'),
    ('startupUrls','Linux startup must retain validated external URL arguments'),
    ('url.scheme()==QStringLiteral("http")','Linux startup must accept HTTP handler launches'),
    ('url.scheme()==QStringLiteral("https")','Linux startup must accept HTTPS handler launches'),
    ('--private','Linux startup must expose private-window command-line launch'),
    ('window.openExternalUrls(startupUrls)','Validated handler URLs must actually open in WebCom'),
]: require('main',token,msg)
for token,msg in [
    ('Exec=webcom %U','Desktop entry must forward URL-handler launches to WebCom'),
    ('MimeType=x-scheme-handler/http;x-scheme-handler/https;text/html;','Desktop entry must advertise HTTP/HTTPS handling'),
    ('Actions=NewPrivateWindow;','Desktop entry must expose a private-window action'),
    ('Exec=webcom --private','Private desktop action must use the explicit private flag'),
]: require('entry',token,msg)
for token,msg in [
    ('xdg-settings set default-web-browser','Desktop installation must not silently make WebCom the default browser'),
    ('xdg-mime default webcom.desktop','Desktop installation must not silently change HTTP/HTTPS associations'),
]: forbid('install',token,msg)

# Build linkage for the new host features.
for token,msg in [
    ('src/linux_desktop_integration.cpp','Native Linux target must compile desktop integration'),
    ('shared/src/runtime_log.cpp','Native Linux target must compile shared runtime logging'),
    ('shared/src/reliability_report_model.cpp','Native Linux target must compile shared reliability reporting'),
]: require('cmake',token,msg)

forbid('main','||url.scheme()==QStringLiteral("webcom")','External URL/IPC launches must never invoke privileged WebCom internal routes')
require('window','void BrowserWindow::openExternalUrls(const QStringList& urls)','External URL launches must use the dedicated safe boundary')

# Native release gate: a successful startup alone never counts as WebEngine acceptance.
for token,msg in [
    ('--acceptance-smoke','Linux native host must expose explicit automated acceptance mode'),
    ('QWebEngineView::loadFinished','Acceptance must wait for a real WebEngine page load'),
    ('runJavaScript','Acceptance must verify JavaScript in the rendered DOM'),
    ('isOffTheRecord()','Acceptance must verify private profile isolation'),
    ('WEBCOM_ACCEPTANCE_JSON=','Native binary must emit machine-readable acceptance evidence'),
    ('kMaxLaunchMessageBytes','IPC URL forwarding must have a bounded input buffer'),
    ('kMaxForwardedUrls','IPC URL forwarding must have a bounded URL count'),
    ('socket->bytesAvailable()>kMaxLaunchMessageBytes-buffer.size()','IPC input bound must be enforced before readAll'),
]: require('main',token,msg)
for token,msg in [
    ('if(name_.isEmpty()){','Private Qt profile must branch before configuring disk storage'),
    ('QWebEngineProfile::MemoryHttpCache','Private mode must avoid disk cache'),
    ('QWebEngineProfile::NoPersistentCookies','Private mode must avoid persistent cookies'),
    ('QWebEngineProfile::PersistentPermissionsPolicy::StoreInMemory','Private mode must not persist permissions'),
]: require('runtime',token,msg)
require('window','if(!privateMode_){\n        bool recovered=false;','Private windows must not load normal saved profile state')
for token,msg in [
    ('QTWEBENGINE_DISABLE_SANDBOX','Acceptance runner must reject disabled Chromium sandbox'),
    ('TemporaryDirectory','Acceptance runner must isolate user profile/data directories'),
    ('parse_evidence','Acceptance runner must validate the evidence contract'),
    ('process_tree_rss_bytes','Acceptance runner must measure real browser/renderer process RSS'),
]: require('smoke_runner',token,msg)
require('smoke_tests','test_missing_proof_rejected','Acceptance evidence parser must have negative tests')
require('cmake','webcom_linux_native_acceptance_runner_selftests','Portable CTest must include acceptance evidence parser tests')
require('ci','xvfb-run','Native CI must execute a real WebEngine X11 smoke')

# Known updater regression: one request creation per operation, never duplicated back-to-back.
forbidden_pattern=re.compile(r'auto\*\s+reply\s*=\s*network->get\(request\);[^\n]*\n\s*auto\*\s+reply\s*=\s*network->get\(request\);')
checks.append((forbidden_pattern.search(text['window']) is None,'Linux updater must not redeclare/start the same reply twice'))
count('window','void BrowserWindow::checkForUpdates()',1,'Linux host must keep exactly one update-check implementation')
count('window','void BrowserWindow::exportRecoveryReport()',1,'Linux host must keep exactly one recovery-export implementation')

failures=[message for ok,message in checks if not ok]
if failures:
    print(f'Linux host source-preflight failed: {len(failures)} of {len(checks)} checks failed',file=sys.stderr)
    for failure in failures: print(' - '+failure,file=sys.stderr)
    sys.exit(1)
print(f'Linux host source-preflight passed: {len(checks)}/{len(checks)} checks.')
