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
    'history_storage': root/'src'/'linux_storage.cpp',
    'history_storage_tests': root/'tests'/'linux_storage_tests.cpp',
    'user_export': root/'src'/'safe_user_export.cpp',
    'user_export_tests': root/'tests'/'safe_user_export_tests.cpp',
    'qa_isolation_negative': root/'scripts'/'test-qa-isolation.py',
    'page': root/'src'/'browser_page.cpp',
    'page_header': root/'src'/'browser_page.h',
    'policy': root/'src'/'internal_navigation_policy.h',
    'policy_tests': root/'tests'/'internal_navigation_policy_tests.cpp',
    'download_policy': root/'src'/'download_safety_policy.h',
    'download_policy_tests': root/'tests'/'download_safety_policy_tests.cpp',
    'package_audit': root/'scripts'/'test-package.py',
    'package_builder': root/'scripts'/'package-tarball.sh',
    'smoke_runner': root/'scripts'/'test-native-acceptance.py',
    'smoke_tests': root/'scripts'/'tests'/'test_native_acceptance.py',
    'candidate_gate': root/'scripts'/'test-release-candidate.py',
    'candidate_gate_tests': root/'scripts'/'tests'/'test_release_candidate.py',
    'ci': root.parent/'.github'/'workflows'/'dual-platform.yml',
    'updater_signature': root/'src'/'update_signature.cpp',
    'updater_signature_header': root/'src'/'update_signature.h',
    'manifest_signer': root/'scripts'/'sign-stable-manifest.py',
    'stable_manifest': root/'scripts'/'new-stable-manifest.sh',
    'appimage_builder': root/'scripts'/'package-appimage.sh',
    'appimage_audit': root/'scripts'/'audit-appimage.py',
    'appimage_tests': root/'scripts'/'tests'/'test_appimage_audit.py',
    'stable_input': root/'scripts'/'verify-stable-appimage.py',
    'stable_input_tests': root/'scripts'/'tests'/'test_stable_appimage.py',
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
    ('views.size()!=1','Native acceptance must enforce a single tab instead of measuring two tabs'),
    ('tab_count','Native acceptance evidence must prove exactly one browser tab'),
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
    ("'tab_count': 1",'Acceptance runner must require one browser tab'),
    ('process_tree_snapshot','Acceptance runner must measure real browser/renderer process RSS'),
    ('verified_browser_pid','Acceptance runner must bind AppImage child process identity to the launched tree'),
    ('memory_observation_seconds','Native memory evidence must require sustained sampling'),
]: require('smoke_runner',token,msg)
require('smoke_runner', "b'--type=renderer'", 'Linux acceptance must distinguish a real Qt renderer from GPU and launcher helpers')
require('smoke_runner', 'renderer_continuity_lost', 'Linux acceptance must fail on renderer loss during RSS sampling')
require('candidate_gate', 'webengine_renderer_continuity_passed', 'Packaged native QA must reject missing renderer-continuity evidence')
require('stable_input', 'webengine_renderer_continuity_passed', 'Linux Stable signing must require renderer-continuity evidence')
require('smoke_runner', "TemporaryFile(mode='w+b')", 'Native acceptance must drain verbose Qt logs to temporary files without pipe deadlocks')
forbid('smoke_runner', 'stdout=subprocess.PIPE', 'Native acceptance stdout must not block behind a full pipe')
forbid('smoke_runner', 'stderr=subprocess.PIPE', 'Native acceptance stderr must not block behind a full pipe')
require('smoke_tests', 'test_verbose_browser_output_cannot_deadlock_smoke', 'Native acceptance must simulate verbose child output')
require('smoke_tests', 'test_multiple_markers_not_hidden_by_verbose_output', 'Native acceptance must reject duplicate proof behind logs')
require('smoke_tests', 'test_verbose_stderr_cannot_deadlock_smoke', 'Native acceptance must simulate verbose stderr output')
require('smoke_tests','test_missing_proof_rejected','Acceptance evidence parser must have negative tests')
require('cmake','webcom_linux_native_acceptance_runner_selftests','Portable CTest must include acceptance evidence parser tests')
require('ci','xvfb-run','Native CI must execute a real WebEngine X11 smoke')
# Linux packaged QA gate must prove the binary shipped in the tarball is
# exactly the native build candidate and passes real WebEngine acceptance.
for token,msg in [
    ('audit_archive','Packaged QA gate must re-audit the exact archive'),
    ('package_binary_sha256','QA evidence must identify the packaged native executable'),
    ('extract_audited_payload','QA must run its isolated extracted package payload'),
    ('expected_hashes','QA extraction must bind every file to audited source hashes'),
    ('validate_smoke','QA must reject incomplete or false Qt evidence'),
    ("'public_release_approved': False",'QA must not declare a public release approved'),
    ('read_audit_report','QA must reject a stale separately saved package audit'),
]: require('candidate_gate',token,msg)
require('candidate_gate_tests','test_wrong_build_binary_fails_before_launch','Packaged candidate gate needs negative binary-identity tests')
require('candidate_gate_tests','test_tampered_payload_is_not_executed','Packaged candidate gate needs hostile payload tests')
require('cmake','webcom_linux_release_candidate_gate_selftests','Portable tests must cover the packaged-candidate QA gate')
require('ci','test-release-candidate.py','Native Linux CI must execute the actual packaged binary')
require('ci','--memory-budget-mib 300','Native Linux packaged QA must enforce the strict idle-smoke memory threshold')
require('ci','Linux/dist/WebCom-v3-Linux-x86_64.tar.gz','Native Linux evidence must preserve the exact QA tarball')


# Latest-65 Stable updater trust and bounded-memory download contract.
for token,msg in [
    ('VerifyManifestSignature(', 'Linux update manifest must be verified before parsing or download'),
    ('processVerifiedManifest(manifestBytes)', 'Only signature-verified bytes may reach manifest parsing'),
    ('WEBCOM_LINUX_UPDATE_PUBKEY_HEX', 'Trusted update public key must be a compile-time build identity'),
    ('setReadBufferSize(256*1024)', 'Package downloads must impose a finite reply buffer'),
    ('state->hash.addData(chunk)', 'Package downloads must hash streaming chunks'),
    ('state->received!=expectedBytes', 'Package downloads must enforce signed exact size'),
    ('state->file.cancelWriting()', 'Rejected packages must not be committed'),
    ('state->file.commit()', 'Only verified updates may be atomically written'),
]: require('window', token, msg)
for token,msg in [
    ('EVP_DigestVerify(', 'Signed Linux manifest must use genuine Ed25519 verification'),
    ('EVP_PKEY_ED25519', 'Verifier must use Ed25519 key type'),
]: require('updater_signature', token, msg)
for token,msg in [
    ('private_key.resolve().is_relative_to(ROOT)', 'Signing key must be kept outside public source tree'),
    ('does not match the pinned public key', 'Signing must require an exact publisher public key pin'),
]: require('manifest_signer', token, msg)
for token,msg in [
    ('Only a verified AppImage', 'Unsigned QA tarballs may not appear as Stable updates'),
    ('WEBCOM_LINUX_MANIFEST_SIGNING_KEY', 'Stable manifest generation must fail without an offline private key'),
]: require('stable_manifest', token, msg)
for token,msg in [
    ('src/update_signature.cpp', 'Native Qt build must compile the manifest verifier'),
    ('OpenSSL::Crypto', 'Native Qt updater must link a verified crypto implementation'),
    ('webcom_linux_update_signature_tests', 'Portable CI must execute update signature regression tests'),
]: require('cmake',token,msg)
require('ci','libssl-dev','Native CI must install the OpenSSL signer verifier dependency')
forbid('window','const QByteArray payload=reply->readAll();',
       'Package downloads must not materialize the entire AppImage in RAM')

# Known updater regression: one request creation per operation, never duplicated back-to-back.
forbidden_pattern=re.compile(r'auto\*\s+reply\s*=\s*network->get\(request\);[^\n]*\n\s*auto\*\s+reply\s*=\s*network->get\(request\);')
checks.append((forbidden_pattern.search(text['window']) is None,'Linux updater must not redeclare/start the same reply twice'))
count('window','void BrowserWindow::checkForUpdates()',1,'Linux host must keep exactly one update-check implementation')
count('window','void BrowserWindow::exportRecoveryReport()',1,'Linux host must keep exactly one recovery-export implementation')

# Latest-83: selected PDF/PNG exports must never destroy existing user files.
for token, message in [
    ('SaveUserExportAtomically(path, pdf, &error)', 'Linux PDF export must commit atomically'),
    ('SaveUserExportAtomically(path, png, &error)', 'Linux screenshot export must commit atomically'),
    ('QPointer<QWebEnginePage> safePage', 'PDF callback must guard closed tabs and profiles'),
    ('pdf.startsWith("%PDF-")', 'PDF callback must reject an empty or malformed renderer result'),
    ('view->grab().save(&buffer, "PNG")', 'Screenshot must encode to memory before saving'),
]: require('window', token, message)
for token, message in [
    ('QSaveFile staged', 'Linux user export must stage in a QSaveFile'),
    ('staged.setDirectWriteFallback(false)', 'Never fall back to direct truncating exports'),
    ('target.isSymbolicLink()', 'Linux user export must reject symlink destinations'),
    ('staged.commit()', 'Export must explicitly atomically commit only after writing'),
]: require('user_export', token, message)
require('user_export_tests', 'SaveUserExportAtomically(symlink, fresh',
        'Native Qt export regressions must test refusing symlink destinations')
require('cmake', 'webcom_linux_user_export_tests', 'Native Qt CTest must execute export regressions')
forbid('window', 'printToPdf(path)', 'Linux PDF must not write directly to user destination')
forbid('window', 'grab().save(path', 'Linux screenshot must not truncate user destination')

# Latest-63: fail-closed renderer origins, privacy, lifecycle and packaging.
for token,msg in [
    ('if(url.scheme()==QStringLiteral("webcom"))','Reject webcom: requests from subframes as well as main frames'),
    ('MayFollowRendererInternalLink','Renderer-to-WebCom commands require explicit trust policy'),
    ('NavigationTypeLinkClicked','Internal renderer commands require real clicked links'),
    ('trustedInternalDocument_ && !internalLoadPending_','Loading/untrusted documents cannot invoke WebCom commands'),
    ('return false;','Rejected internal URLs must not reach the WebEngine renderer'),
    ('loadTrustedInternalHtml','Internal HTML must be loaded explicitly by the host'),
]: require('page',token,msg)
for token,msg in [
    ('trustedInternalDocument_','WebEngine page must track host-created internal document trust'),
    ('internalLoadPending_','WebEngine page must distinguish loading documents'),
]: require('page_header',token,msg)
require('policy','trusted_internal_document && user_clicked_link && main_frame',
        'Internal route authorization must reject remote, scripted and subframe requests')
require('policy_tests','for(int trusted=0;trusted<2;++trusted)',
        'Portable internal navigation policy must test all eight trust combinations')
for token,msg in [
    ('root_(privateMode?std::filesystem::path{}:','Private windows must not create/read normal profile data root'),
    ('releaseWebEngineViews();','Profile switching/destruction must release renderers'),
    ('for(auto* view:findChildren<QWebEngineView*>())','Renderer cleanup must include auxiliary views'),
    ('delete view;','WebEngine page/view must be destroyed before its owning profile'),
    ('loadTrustedInternalHtml(internalHtml(route))','Internal pages must use trusted host-owned page load'),
    ('Content-Security-Policy','Internal HTML must disable remote/script content by CSP'),
    ('&#39;','HTML attribute escaping must cover apostrophes'),
    ('if(privateMode_)return;auto*v=currentView();','Private windows must not write normal bookmarks'),
    ('if(privateMode_||SaveSearchPreferences','Private search preferences must remain in memory'),
    ('if(!privateMode_)SaveRecentlyClosed','Private data cleanup must not write recently closed state'),
    ('QMessageBox::question(this,"Clear browsing history"','Permanent history deletion must require confirmation'),
    ('QMessageBox::question(this,"Clear Recently Closed"','Recently Closed deletion must require confirmation'),
]: require('window',token,msg)
forbid('window','https://webcom.internal/',
       'Internal browser pages must not use a spoofable remote HTTPS origin')
require('cmake','webcom_linux_internal_navigation_policy_tests',
        'Portable CTest must compile and run internal command trust policy')
for token,msg in [
    ('Unexpected package payload','Unsigned QA packaging must reject stale/unreviewed files'),
    ('ELF64 x86_64','Unsigned QA packaging must enforce target binary platform'),
    ('Dangerous package file permissions','Unsigned QA packaging must reject executable-write/privileged modes'),
    ('files_sha256','Unsigned QA packaging must emit per-file checksum evidence'),
    ('Non-reproducible owner/time','Unsigned QA packaging must normalize metadata'),
]: require('package_audit',token,msg)
require('package_builder','rm -rf "$ROOT/dist/WebCom"',
        'Linux package staging must clear prior payload files')


# Latest-66: fail-closed Linux AppImage build and offline Stable signing gate.
for token,msg in [
    ('--release-candidate', 'Production AppImage mode must be explicit'),
    ('--qa', 'Unsigned QA AppImages must be clearly marked'),
    ('--require-production-config', 'Production AppImage must require the publisher key and endpoint'),
    ('audit-appimage.py', 'Both staged and finished AppImage payloads must be audited'),
    ('chmod 0755', 'Package staging must normalize inherited group-directory permissions'),
    ('trap ', 'Failed AppImage builds must remove stale candidate artifacts'),
]: require('appimage_builder', token, msg)
for token,msg in [
    ('QtWebEngineProcess', 'AppImage audit must inspect the packaged Chromium subprocess'),
    ('qtwebengine_resources.pak', 'AppImage audit must inspect Chromium resource blobs'),
    ('libqxcb.so', 'AppImage audit must require the X11 plugin'),
    ('libqwayland', 'AppImage audit must require native Wayland support'),
    ('digest(binary) != expected_hash', 'AppImage executable must match the native build'),
    ('--appimage-extract', 'AppImage auditor must independently unpack the completed package'),
    ('publisher Ed25519 pin', 'Release candidate requires a publisher-owned update key'),
    ('public_release_approved', 'AppImage audit must never self-approve a public release'),
]: require('appimage_audit', token, msg)
for token,msg in [
    ('test_symlink_outside_bundle_rejected', 'AppImage auditor needs a symlink escape regression'),
    ('test_modified_cache_not_enough_without_rebuilt_binary', 'Release config must be bound to compiled code'),
]: require('appimage_tests', token, msg)
for token,msg in [
    ('WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT', 'Manifest signer must require audited AppImage evidence'),
    ('verify-stable-appimage.py', 'Manifest signer must revalidate candidate hash before signing'),
]: require('stable_manifest', token, msg)
for token,msg in [
    ('payload_extracted_from_appimage', 'Stable signer must require finished-package audit'),
    ('appimage_sha256', 'Stable signer must bind to exact published package checksum'),
    ('production_update_configured', 'Stable signer must require a pinned production build'),
]: require('stable_input', token, msg)
require('stable_input_tests', 'test_modified_candidate_rejected', 'Stable input gate must reject modified package bytes')
require('cmake', 'webcom_linux_appimage_audit_selftests', 'Portable CTest must cover the AppImage audit')
require('cmake', 'webcom_linux_stable_appimage_gate_selftests', 'Portable CTest must cover Stable input identity')
for token,msg in [
    ('QPointer<BrowserWindow> safeWindow', 'Async Reader must guard destroyed browser window'),
    ('QPointer<QWebEngineView> safeView', 'Async Reader must guard destroyed tab view'),
    ('QPointer<QWebEnginePage> sourcePage', 'Async Reader must guard replaced WebEngine page'),
    ('safeView->url()!=sourceUrl', 'Async Reader must ignore responses after navigation'),
]: require('window', token, msg)


# Latest-68: public Linux Stable signing must have independent exact-AppImage
# normal-profile runtime proof from both display servers. Portable tests test
# the policy; only native Qt/Wayland machines can actually produce the evidence.
for token,msg in [
    ('--x11-runtime-report', 'Stable signer must require X11 native AppImage evidence'),
    ('--wayland-runtime-report', 'Stable signer must require Wayland native AppImage evidence'),
    ('--expected-pinned-public-key', 'Stable verifier must bind the actual publisher key to the offline signing pin'),
    ("'normal_profile_storage_present': True", 'Stable signer must require disk-backed Qt profile proof'),
    ("'sampled_peak_process_tree_rss_mib'", 'Stable signer must bind measured native memory evidence'),
]: require('stable_input',token,msg)
for token,msg in [
    ('WEBCOM_LINUX_X11_RUNTIME_REPORT', 'Stable signing must refuse missing X11 QA report'),
    ('WEBCOM_LINUX_WAYLAND_RUNTIME_REPORT', 'Stable signing must refuse missing Wayland QA report'),
]: require('stable_manifest',token,msg)
require('cmake','webcom_linux_appimage_runtime_gate_selftests','Portable CTest must test exact-AppImage runtime QA gate')
require('smoke_runner','args.report.unlink(missing_ok=True)','Native smoke failure must invalidate stale success evidence')

# Latest-67: deliberate download consent and actual normal-profile smoke.
for token,msg in [
    ('void BrowserWindow::onDownload(QWebEngineDownloadRequest* item)', 'Downloads must use a dedicated host gate'),
    ('QFileDialog::getSaveFileName', 'Downloads must require an explicit save destination'),
    ('IsSafeSuggestedDownloadName', 'Downloads must validate proposed and selected filenames'),
    ('MayPromptForDownload', 'Renderer downloads must have a prompt rate limit'),
    ('target.exists()', 'Download choices must not intentionally overwrite files'),
    ('target.isSymLink()', 'Download choices must not follow existing symlinks'),
    ('item->cancel()', 'Rejected downloads must be cancelled'),
    ('item->setDownloadFileName(target.fileName())', 'Downloads must use the user-selected name'),
    ('item->accept()', 'Only deliberately selected downloads can be started'),
    ('DownloadRequested', 'Automatically started page downloads must be blocked'),
]: require('window',token,msg)
for token,msg in [
    ('kMaxDownloadPromptsPerMinute', 'Native download prompts must be bounded'),
    ('kDownloadPromptWindowMs', 'Download prompt limits must have a finite window'),
    ('name == ".."', 'Unsafe suggested filenames must be rejected'),
]: require('download_policy',token,msg)
require('download_policy_tests','MayPromptForDownload','Download policy must have compiled unit tests')
require('cmake','webcom_linux_download_safety_policy_tests','Portable CTest must run download safety tests')
for token,msg in [
    ('--acceptance-normal-smoke','Linux must support a normal-profile native smoke'),
    ('WEBCOM_ACCEPTANCE_ISOLATED','Normal smoke must require isolated QA state'),
    ('SaveOnboardingState','Normal smoke must not create a second welcome tab'),
    ('profile_mode','Native evidence must identify the profile mode'),
]: require('main',token,msg)
for token,msg in [
    ("'WEBCOM_ACCEPTANCE_ISOLATED': '1'", 'Smoke runner must explicitly isolate test state'),
    ("mode == 'normal'", 'Smoke runner must support a real normal profile'),
    ("'normal_profile_storage_present'", 'Normal smoke must prove disk-backed profile path'),
]: require('smoke_runner',token,msg)
require('candidate_gate',"smoke_mode == 'normal'",'Packaged QA gate must run normal profile mode')
require('candidate_gate_tests','test_normal_profile_candidate_requires_normal_storage_proof','Packaged QA must reject forged normal storage evidence')
require('ci','--smoke-mode normal','Native CI must enforce a normal-profile 300 MiB test on the packaged browser')

# Latest-77: normal browser data must survive failed history commits, and
# the Linux acceptance switches must refuse an ordinary HOME/XDG profile.
for token,msg in [
    ('#include <QSaveFile>', 'History persistence must use atomic Qt SaveFile staging'),
    ('setDirectWriteFallback(false)', 'Failed history replacement must never fall back to writing the old file'),
    ('return out.commit()', 'History persistence must only succeed after atomic commit'),
    ('out.cancelWriting()', 'Partial writes must discard the temporary history output'),
]: require('history_storage', token, msg)
forbid('history_storage', 'std::filesystem::remove(path',
       'Failed history rename must never delete the existing history file')
for token,msg in [
    ('HasIsolatedAcceptanceStorage()', 'Native QA switches must enforce isolated storage'),
    ('WEBCOM_ACCEPTANCE_ROOT', 'QA root identity must be supplied by the runner'),
    ('root+QStringLiteral("/data/")', 'Qt normal-profile path must stay inside isolated XDG data'),
]: require('main', token, msg)
require('smoke_runner', "'WEBCOM_ACCEPTANCE_ROOT': str(root)",
        'Smoke runner must pass the actual temporary data root to native browser')
require('qa_isolation_negative', 'proc.returncode != 7',
        'Native negative QA must reject unsafe acceptance mode')
require('ci', 'test-qa-isolation.py --binary Linux/build/webcom',
        'Native CI must execute acceptance-isolation negative cases')
require('cmake', 'webcom_linux_history_storage_tests',
        'Native Qt CTest must cover real atomic Linux history storage')
require('history_storage_tests', '::chmod(root.c_str(),0500)',
        'Qt-native regression must show failed writes preserve history')

# The baseline checks above run earlier: recompute final result including Latest-63.
failures=[message for ok,message in checks if not ok]
if failures:
    print(f'Linux host source-preflight failed: {len(failures)} of {len(checks)} checks failed',file=sys.stderr)
    for failure in failures: print(' - '+failure,file=sys.stderr)
    sys.exit(1)
print(f'WebCom v3 Linux source checks passed: {len(checks)}/{len(checks)} checks.')
