import pytest

from devteam.config import Settings
from devteam.schemas import CodeBundle, CodeFile
from devteam.workspace import clean_path, merge_bundle, write_tree


@pytest.mark.parametrize(
    "bad",
    ["../x.py", "/etc/passwd.py", "a/../../b.py", "C:/x.py", ".env", "a/.hidden/x.py",
     "run.sh", "pkg/bin.exe", "conftest.py", "pytest.ini", "a b.py", ""],
)  # fmt: skip
def test_rejects_unsafe_paths(bad):
    with pytest.raises(ValueError):
        clean_path(bad)


def test_accepts_normal_paths():
    assert clean_path("pkg/mod.py") == "pkg/mod.py"
    assert clean_path("./pkg//mod.py") == "pkg/mod.py"
    assert clean_path("tests/conftest.py") == "tests/conftest.py"
    assert clean_path(".gitignore") == ".gitignore"


def test_merge_limits_and_rejections():
    s = Settings(_env_file=None, max_files=2, max_file_kb=1)
    bundle = CodeBundle(
        files=[
            CodeFile(path="a.py", content="x"),
            CodeFile(path="../evil.py", content="x"),
            CodeFile(path="big.py", content="x" * 2048),
            CodeFile(path="b.py", content="x"),
            CodeFile(path="c.py", content="x"),
        ]
    )
    files, written, rejected = merge_bundle({}, bundle, s)
    assert sorted(files) == ["a.py", "b.py"]
    assert len(rejected) == 3


def test_write_tree_stays_inside(tmp_path):
    write_tree(tmp_path, {"a/b.py": "1"})
    assert (tmp_path / "a" / "b.py").read_text() == "1"
    with pytest.raises(ValueError):
        write_tree(tmp_path, {"../x.py": "1"})
