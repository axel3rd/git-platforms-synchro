import json
import pytest
from modules.git_filesystem_config import GitLocalRepoConfigJsonObject


def write_json_file(path):
    data = {
        "name": "spring-petclinic",
        "description": "Sample Spring Boot PetClinic Application",
        "branches": {
            "test": "4cdb70782739fd22ebe7412ae1cda8a92d7161b4",
            "main": "6148ddd9671ccab86a3f0ae2dfa77d833b713ee8"
        },
        "tags": {
            "1.5.x": "1fdc5f22d58eeb8ea2395f81d84854439141a848"
        }
    }

    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def test_no_file(tmp_path):
    file_path = str(tmp_path) + '/test.json'
    config = GitLocalRepoConfigJsonObject(file_path)
    config.load()

    assert config.name == ""
    assert config.description == ""
    assert not config.has_branch("test")
    assert not config.has_tag("1.5.x")
    assert config.branches == {}
    assert config.tags == {}


def test_gets(tmp_path):
    file_path = str(tmp_path) + '/test.json'
    write_json_file(file_path)
    config = GitLocalRepoConfigJsonObject(file_path)
    config.load()

    assert config.name == "spring-petclinic"
    assert config.description == "Sample Spring Boot PetClinic Application"
    assert config.has_branch("test")
    assert config.get_branch("test") == "4cdb70782739fd22ebe7412ae1cda8a92d7161b4"
    assert config.has_branch("main")
    assert config.get_branch("main") == "6148ddd9671ccab86a3f0ae2dfa77d833b713ee8"
    assert config.has_tag("1.5.x")
    assert config.get_tag("1.5.x") == "1fdc5f22d58eeb8ea2395f81d84854439141a848"


def test_write(tmp_path):
    file_path = str(tmp_path) + '/test.json'
    write_json_file(file_path)
    config = GitLocalRepoConfigJsonObject(file_path)
    config.load()

    config.name = "new-name"
    config.description = "new-description"
    config.add_branch("new-branch", "1234567890abcdef")
    config.add_tag("new-tag", "abcdef1234567890")
    config.save()

    config.load()

    assert config.name == "new-name"
    assert config.description == "new-description"
    assert config.has_branch("new-branch")
    assert config.get_branch("new-branch") == "1234567890abcdef"
    assert config.has_tag("new-tag")
    assert config.get_tag("new-tag") == "abcdef1234567890"


def test_clear_all(tmp_path):
    file_path = str(tmp_path) + '/test.json'
    write_json_file(file_path)
    config = GitLocalRepoConfigJsonObject(file_path)
    config.load()

    config.clear()
    config.save()

    config.load()
    assert config.name == ""
    assert config.description == ""
    assert not config.has_branch("test")
    assert not config.has_tag("1.5.x")
    assert config.branches == {}
    assert config.tags == {}
    assert config.to_dict() == {
        "name": "",
        "description": "",
        "branches": {},
        "tags": {}
    }
    assert str(config) == json.dumps({
        "name": "",
        "description": "",
        "branches": {},
        "tags": {}
    }, ensure_ascii=False, indent=4)

    assert repr(config) == (
        f"GitLocalRepoConfigJsonObject("
        f"name={config.name!r}, "
        f"filename={str(config.filename)!r})")


def test_operations(tmp_path):
    file_path = str(tmp_path) + '/test.json'
    write_json_file(file_path)
    config = GitLocalRepoConfigJsonObject(file_path)
    config.load()

    config.remove_branch("test")
    config.remove_tag("1.5.x")
    config.save()

    config.load()

    assert not config.has_branch("test")
    assert not config.has_tag("1.5.x")
    assert config.has_branch("main")

    config.clear_branches()
    config.clear_tags()
    config.save()

    config.load()

    assert not config.has_branch("main")
    assert not config.has_tag("new-tag")


def test_errors(tmp_path):
    file_path = str(tmp_path) + '/test.json'
    config = GitLocalRepoConfigJsonObject(file_path)
    config.load()

    with pytest.raises(TypeError):
        config.name = 123
    with pytest.raises(TypeError):
        config.description = 123
    with pytest.raises(TypeError):
        config.branches = 123
    with pytest.raises(TypeError):
        config.tags = 123
    with pytest.raises(TypeError):
        config.add_branch(123, 'commit1')
    with pytest.raises(TypeError):
        config.add_branch('name', 123)
    with pytest.raises(TypeError):
        config.add_branch(123, 123)

    with pytest.raises(TypeError):
        config.add_tag(123, 'commit1')
    with pytest.raises(TypeError):
        config.add_tag('name', 123)
    with pytest.raises(TypeError):
        config.add_tag(123, 123)
