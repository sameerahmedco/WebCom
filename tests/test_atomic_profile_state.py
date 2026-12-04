"""Release guard: update/consent state replacement must never delete the old target."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AtomicProfileStateTest(unittest.TestCase):
    def test_shared_implementation_is_identical(self):
        for name in ('atomic_file_write.h', 'update_model.cpp', 'onboarding_model.cpp',
                     'update_automation_model.cpp', 'update_retry_model.cpp',
                     'update_recovery_model.cpp', 'runtime_log.cpp'):
            self.assertEqual((ROOT / 'Windows/src' / name).read_bytes(),
                             (ROOT / 'Linux/shared/src' / name).read_bytes(), name)

    def test_update_and_consent_writers_have_no_delete_before_replace(self):
        for platform in ('Windows/src', 'Linux/shared/src'):
            base = ROOT / platform
            update = (base / 'update_model.cpp').read_text()
            onboarding = (base / 'onboarding_model.cpp').read_text()
            self.assertIn('AtomicWritePrivateTextFile(path, content, error, "update transaction state")', update)
            self.assertIn('AtomicWritePrivateTextFile(path, content, error, "update settings")', update)
            self.assertIn('AtomicWritePrivateTextFile(path, content, error, "onboarding state")', onboarding)
            self.assertNotIn('std::filesystem::remove(path', update)
            self.assertNotIn('std::filesystem::remove(path', onboarding)
            self.assertNotIn('updates.v1.tmp', update)
            self.assertNotIn('onboarding.v1.tmp', onboarding)

    def test_scheduler_and_retry_writers_never_delete_previous_state(self):
        for platform in ('Windows/src', 'Linux/shared/src'):
            base = ROOT / platform
            for name, state_file in (
                ('update_automation_model.cpp', 'update-automation.v1'),
                ('update_retry_model.cpp', 'update-retry.v1'),
                ('update_recovery_model.cpp', 'recovery.v1'),
            ):
                source = (base / name).read_text()
                self.assertIn('AtomicWritePrivateTextFile(', source)
                self.assertIn(state_file, source)
                self.assertNotIn('std::filesystem::remove(path', source)
                self.assertNotIn(state_file + '.tmp', source)

    def test_runtime_session_marker_and_log_rotation_preserve_old_evidence(self):
        for platform in ('Windows/src', 'Linux/shared/src'):
            source = (ROOT / platform / 'runtime_log.cpp').read_text()
            self.assertIn('AtomicWritePrivateTextFile(SessionStatePath(root)', source)
            self.assertIn('MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH', source)
            self.assertIn('std::filesystem::rename(current, previous, ec)', source)
            self.assertNotIn('temp += ".tmp"', source)
            self.assertNotIn('std::filesystem::remove(path, ec)', source)
            self.assertNotIn('std::filesystem::remove(previous, ec)', source)

    def test_atomic_writer_uses_exclusive_temp_creation_and_replacement(self):
        for platform in ('Windows/src', 'Linux/shared/src'):
            source = (ROOT / platform / 'atomic_file_write.h').read_text()
            for token in ('CREATE_NEW', 'MOVEFILE_REPLACE_EXISTING', 'MOVEFILE_WRITE_THROUGH',
                          'O_EXCL', 'O_NOFOLLOW', 'fsync(file)', 'rename(temporary.c_str()',
                          'unlink(temporary.c_str()'):
                self.assertIn(token, source)
            self.assertNotIn('std::filesystem::remove(destination', source)


if __name__ == '__main__':
    unittest.main()
