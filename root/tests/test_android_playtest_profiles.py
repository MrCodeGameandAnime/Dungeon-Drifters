import json

import pytest

from tools.android_playtest_profiles import REPOSITORY, backup, external_directory, restore, verify


class FakeDevice:
    def __init__(self, profiles=None, running=False):
        self.files = dict(profiles or {})
        self.running = running
        self.writes = []

    def require_stopped(self):
        if self.running:
            raise ValueError("Game is running")

    def profiles(self):
        return sorted(self.files)

    def read(self, name):
        return self.files[name]

    def write_new(self, name, data):
        assert name not in self.files
        self.files[name] = data
        self.writes.append(name)


def test_backup_restore_is_exact_and_idempotent(tmp_path):
    profiles = {"profile.json": b'{"progress":1}', "profile-2.json": b'{"progress":2}'}
    directory = tmp_path / "backup"
    backup(FakeDevice(profiles), directory)
    assert verify(directory) == profiles
    target = FakeDevice()
    restore(target, directory)
    assert target.files == profiles
    restore(target, directory)
    assert sorted(target.writes) == sorted(profiles)


def test_corruption_and_existing_different_saves_are_rejected(tmp_path):
    directory = tmp_path / "backup"
    backup(FakeDevice({"profile.json": b'{"progress":1}'}), directory)
    target = FakeDevice({"profile.json": b'{"progress":2}'})
    with pytest.raises(ValueError, match="overwrite"):
        restore(target, directory)
    assert not target.writes
    (directory / "profile.json").write_bytes(b'{"progress":3}')
    with pytest.raises(ValueError, match="verification"):
        verify(directory)


def test_running_empty_and_repository_backups_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="running"):
        backup(FakeDevice(running=True), tmp_path / "running")
    with pytest.raises(ValueError, match="No profiles"):
        backup(FakeDevice(), tmp_path / "empty")
    with pytest.raises(ValueError, match="outside"):
        external_directory(REPOSITORY / "backup")
