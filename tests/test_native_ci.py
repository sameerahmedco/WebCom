"""Keep native Windows/X11/Wayland acceptance from disappearing in CI.

These are source-contract tests only; a passing test does not represent a
real Windows, X11 or Wayland launch. The actual GitHub runner must execute it.
"""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeCIContract(unittest.TestCase):
    def test_root_windows_requires_real_runtime_and_memory(self):
        workflow = (ROOT/'.github/workflows/dual-platform.yml').read_text()
        self.assertIn('Test-WindowsAcceptance.ps1', workflow)
        self.assertIn('-SkipBuild -MeasureMemory -MemorySamples 10 -WorkingSetBudgetMiB 300', workflow)
        self.assertIn('build.cmd', workflow)
        self.assertIn('Windows/acceptance/native-ci-x64/', workflow)
        self.assertNotIn('SkipRuntimeSmoke', workflow)
        windows_acceptance = (ROOT/'Windows/scripts/Test-WindowsAcceptance.ps1').read_text()
        memory = (ROOT/'Windows/scripts/Measure-WebComMemory.ps1').read_text()
        self.assertIn("'-RequireWebViewProcess'", windows_acceptance)
        self.assertIn('$summary.WebViewProcessCount -lt 1', memory)
        self.assertIn('memory acceptance cannot be skipped', windows_acceptance)
        self.assertIn("'memory-one-tab.json'", windows_acceptance)

    def test_windows_native_smoke_requires_isolated_dom_javascript_proof(self):
        harness = (ROOT/'Windows/scripts/Test-WindowsAcceptance.ps1').read_text()
        browser = (ROOT/'Windows/src/app.cpp').read_text()
        verifier = (ROOT/'scripts/verify-native-qa.py').read_text()
        self.assertIn("$domNonce = [Guid]::NewGuid().ToString('N')", harness)
        self.assertIn("$domProof = Join-Path $qaRoot 'native-dom-proof.json'", harness)
        self.assertIn('ConvertFrom-Json -ErrorAction Stop', harness)
        self.assertIn('if (-not $smokeResult.domJavascriptVerified)', harness)
        self.assertIn('native-dom-proof.json.tmp', browser)
        self.assertIn('ICoreWebView2ExecuteScriptCompletedHandler', browser)
        self.assertIn('GetEnvironmentVariableW(L"WEBCOM_QA_MODE"', browser)
        self.assertIn('IsLocalFileUrl(current->url)', browser)
        self.assertIn('domJavascriptVerified', verifier)
        self.assertNotIn('QTWEBENGINE_DISABLE_SANDBOX=1', harness)

    def test_windows_bundle_staging_drops_old_artifacts_before_compile(self):
        build = (ROOT/'Windows/scripts/Build.ps1').read_text()
        obsolete = build.index('foreach ($obsolete in @($packageDirectory, $packageZip))')
        compile_step = build.index('Invoke-Checked $cmakePath')
        self.assertLess(obsolete, compile_step)
        self.assertIn('Remove-Item -LiteralPath $obsolete -Recurse -Force -ErrorAction Stop', build)
        self.assertIn('Could not clear obsolete release output', build)
        self.assertIn('if (-not $SkipUiTests -and (Test-Path -LiteralPath $uiTestBinary))', build)
        self.assertNotIn('Compress-Archive -LiteralPath $packageDirectory -DestinationPath $packageZip -Force', build)

    def test_windows_native_report_hashes_all_critical_package_assets(self):
        script = (ROOT/'Windows/scripts/Test-WindowsAcceptance.ps1').read_text()
        self.assertIn('webView2LoaderSha256', script)
        self.assertIn('uiReplaySha256', script)
        self.assertIn('blockerFilesSha256', script)
        self.assertIn('packageIntegrity = $packageIntegrity', script)
        verifier = (ROOT/'scripts/verify-native-qa.py').read_text()
        self.assertIn('Windows portable ZIP is missing critical runtime assets', verifier)
        self.assertIn('Windows package critical file hash differs', verifier)

    def test_linux_ci_uses_real_wayland_compositor(self):
        workflow = (ROOT/'.github/workflows/dual-platform.yml').read_text()
        script = (ROOT/'Linux/scripts/ci-wayland-smoke.sh').read_text()
        self.assertIn('weston libwayland-client0', workflow)
        self.assertIn('ci-wayland-smoke.sh', workflow)
        self.assertIn('-m qtwebengine qtwebchannel qtpositioning qtwayland', workflow)
        self.assertIn('export QT_QPA_PLATFORM_PLUGIN_PATH=', script)
        self.assertIn('export LD_LIBRARY_PATH=', script)
        self.assertIn('Missing QtWayland platform plugin', script)
        self.assertIn('weston --backend=headless-backend.so', script)
        self.assertIn('--platform wayland --mode normal', script)
        self.assertIn('--platform wayland --smoke-mode normal --memory-budget-mib 300', script)
        self.assertIn('--smoke-mode normal --memory-budget-mib 300', workflow)
        self.assertNotIn('--no-sandbox', script)

    def test_wayland_sdk_preflight_requires_webengine_and_qtwayland(self):
        script = ROOT/'Linux/scripts/ci-wayland-smoke.sh'
        with tempfile.TemporaryDirectory(prefix='webcom-qt-check-') as temp:
            qt = Path(temp)
            (qt/'lib').mkdir()
            (qt/'plugins/platforms').mkdir(parents=True)
            env = {**os.environ, 'WEBCOM_QT_ROOT': str(qt)}
            def run():
                return subprocess.run(['bash', str(script), '--check-qt-runtime'],
                                      capture_output=True, text=True, env=env, timeout=8)
            missing_core = run()
            self.assertNotEqual(missing_core.returncode, 0)
            self.assertIn('Missing native Qt', missing_core.stderr)
            (qt/'lib/libQt6Core.so.6').touch()
            (qt/'lib/libQt6WebEngineCore.so.6').touch()
            missing_plugin = run()
            self.assertNotEqual(missing_plugin.returncode, 0)
            self.assertIn('Missing QtWayland', missing_plugin.stderr)
            (qt/'plugins/platforms/libqwayland-generic.so').touch()
            present = run()
            self.assertEqual(present.returncode, 0, present.stderr)
            self.assertIn(str(qt), present.stdout)

    def test_linux_signing_still_needs_exact_appimage_proofs(self):
        gate = (ROOT/'Linux/scripts/verify-stable-appimage.py').read_text()
        self.assertIn('validate_runtime_report', gate)
        self.assertIn("('xcb', x11_report), ('wayland', wayland_report)", gate)
        self.assertIn("'rss_sample_count'", gate)
        self.assertIn("'memory_observation_seconds'", gate)
        self.assertIn('sustained one-tab memory sampling', gate)

    def test_appimage_pid_evidence_binds_to_actual_executable(self):
        native = (ROOT/'Linux/scripts/test-native-acceptance.py').read_text()
        self.assertIn("Path(executable).name == 'webcom'", native)
        self.assertIn("verified_browser_pid(evidence['pid'], observed_browser_pids)", native)
        self.assertIn('memory_observation_seconds', native)
        self.assertIn("TemporaryFile(mode='w+b')", native)
        self.assertNotIn('stdout=subprocess.PIPE', native)



if __name__ == '__main__':
    unittest.main()
