import re
import sys
import json
import shutil
import pytest
import git_platforms_synchro
from git import GitCommandError
from unittest.mock import patch
from pytest_httpserver import HTTPServer
from tests.test_utils import get_url_root, expect_request, mock_cloned_repo, load_json


def get_test_args_github_to_gitea(httpserver: HTTPServer):
    testargs = ['prog', '--from-url', get_url_root(httpserver), '--from-type', 'GitHub', '--from-login', 'foo', '--from-password', 'bar',
                '--to-url', get_url_root(httpserver), '--to-type', 'Gitea', '--to-login', 'foo', '--to-password', 'bar', '--from-org', 'spring-projects', '--to-org', 'MyOrg', '--repos-include', 'spring-petclinic', '--branches-include', 'main,springboot3']
    return testargs


def prepare_github_with_spring_projects(httpserver: HTTPServer, prepare_branches: bool = True, prepare_tags: bool = True):
    # GitHub with spring-projects
    expect_request(httpserver, 'github', '/users/spring-projects')
    expect_request(httpserver, 'github', '/users/spring-projects/repos')
    expect_request(httpserver, 'github', '/repos/spring-projects/spring-petclinic')
    if prepare_branches:
        expect_request(httpserver, 'github', '/repos/spring-projects/spring-petclinic/branches')
    if prepare_tags:
        expect_request(httpserver, 'github', '/repos/spring-projects/spring-petclinic/tags')


def prepare_gitea_with_spring_projects(httpserver: HTTPServer, prepare_branches: bool = True, prepare_tags: bool = True, update_commit: bool = False):
    expect_request(httpserver, 'gitea', '/api/v1/users/MyOrg')
    expect_request(httpserver, 'gitea', '/api/v1/users/MyOrg/repos', query_string='page=1')
    httpserver.expect_request('/api/v1/users/MyOrg/repos', query_string='page=2').respond_with_json([])
    expect_request(httpserver, 'gitea', '/api/v1/repos/MyOrg/spring-petclinic')
    if prepare_branches:
        if update_commit:
            expect_request(
                httpserver,
                'gitea',
                '/api/v1/repos/MyOrg/spring-petclinic/branches',
                query_string='page=1',
                str_to_replace='6148ddd9671ccab86a3f0ae2dfa77d833b713ee8',
                str_replacement='bbbbddd9671ccab86a3f0ae2dfa77d833b713ee8')
        else:
            expect_request(httpserver, 'gitea', '/api/v1/repos/MyOrg/spring-petclinic/branches', query_string='page=1')
        httpserver.expect_request('/api/v1/repos/MyOrg/spring-petclinic/branches', query_string='page=2').respond_with_json([])
    if prepare_tags:
        expect_request(httpserver, 'gitea', '/api/v1/repos/MyOrg/spring-petclinic/tags', query_string='page=1')
        httpserver.expect_request('/api/v1/repos/MyOrg/spring-petclinic/tags', query_string='page=2').respond_with_json([])


def test_git_type_undefined(httpserver: HTTPServer):
    url_root = get_url_root(httpserver)
    testargs = [
        'prog',
        '--from-url',
        url_root,
        '--to-url',
        httpserver.url_for('/'),
        '--to-login',
        'foo',
        '--to-password',
        'bar',
        '--from-org',
        'spring-projects',
        '--to-org',
        'new-org']

    with patch.object(sys, 'argv', testargs):
        with pytest.raises(ValueError, match='Type "" not supported or not detected from URL "' + url_root + '".'):
            git_platforms_synchro.main()


def test_from_github_proxy_not_implemented(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    testargs = ['prog', '--dry-run', '--from-url', get_url_root(httpserver), '--from-type', 'GitHub', '--from-proxy', 'http://my-proxy:8080', '--from-login', 'ghu_foo1234567890abcdef',  # NOSONAR : Testing value
                '--to-url', get_url_root(httpserver), '--to-type', 'GitHub', '--to-login', 'foo', '--to-password', 'bar', '--from-org', 'spring-projects', '--to-org', 'spring-projects', '--repos-include', 'spring-petclinic', '--branches-include', 'main,springboot3']

    with patch.object(sys, 'argv', testargs):
        with pytest.raises(NotImplementedError, match=re.escape('Proxy not implemented yet for GitHubClient (PyGithub#2426). Please use HTTP_PROXY/HTTPS_PROXY/NO_PROXY environment variables.')):
            git_platforms_synchro.main()


def test_same_from_to_github_no_auth(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_github_with_spring_projects(httpserver)

    testargs = [
        'prog',
        '--dry-run',
        '--from-url',
        get_url_root(httpserver),
        '--from-type',
        'GitHub',
        '--to-url',
        get_url_root(httpserver),
        '--to-type',
        'GitHub',
        '--to-login',
        'foo',
        '--to-password',
        'bar',
        '--from-org',
        'spring-projects',
        '--to-org',
        'spring-projects',
        '--repos-include',
        'spring-petclinic',
        '--branches-include',
        'main,springboot3']
    with patch.object(sys, 'argv', testargs):
        git_platforms_synchro.main()

    assert 'Already synchronized.' in caplog.text
    assert 'All branches already synchronized, do tags only...' not in caplog.text


def test_same_from_to_github_token(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_github_with_spring_projects(httpserver)

    testargs = [
        'prog',
        '--dry-run',
        '--from-url',
        get_url_root(httpserver),
        '--from-type',
        'GitHub',
        '--from-login',
        'ghu_foo1234567890abcdef',
        '--to-url',
        get_url_root(httpserver),
        '--to-type',
        'GitHub',
        '--to-login',
        'foo',
        '--to-password',
        'bar',
        '--from-org',
        'spring-projects',
        '--to-org',
        'spring-projects',
        '--repos-include',
        'spring-petclinic',
        '--branches-include',
        'main,springboot3']
    with patch.object(sys, 'argv', testargs):
        git_platforms_synchro.main()

    assert 'Already synchronized.' in caplog.text
    assert 'All branches already synchronized, do tags only...' not in caplog.text


def test_same_from_to_gitea(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_gitea_with_spring_projects(httpserver)

    testargs = [
        'prog',
        '--dry-run',
        '--from-url',
        get_url_root(httpserver),
        '--from-type',
        'Gitea',
        '--from-login',
        'foo',
        '--from-password',
        'bar',
        '--to-url',
        get_url_root(httpserver),
        '--to-type',
        'Gitea',
        '--to-login',
        'foo',
        '--to-password',
        'bar',
        '--from-org',
        'MyOrg',
        '--to-org',
        'MyOrg',
        '--repos-include',
        'spring-petclinic',
        '--branches-include',
        'main,springboot3']
    with patch.object(sys, 'argv', testargs):
        git_platforms_synchro.main()

    assert 'Already synchronized.' in caplog.text
    assert 'All branches already synchronized, do tags only...' not in caplog.text


def test_from_github_empty_repo(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_github_with_spring_projects(httpserver, prepare_branches=False)
    httpserver.expect_request('/repos/spring-projects/spring-petclinic/branches').respond_with_data('[]')
    prepare_gitea_with_spring_projects(httpserver)

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver)):
        git_platforms_synchro.main()

    assert 'Repository has no branches on "from" platform, skipping.' in caplog.text


def test_from_github_to_gitea_repo_create(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_github_with_spring_projects(httpserver)

    # Gitea with "Empty" org
    expect_request(httpserver, 'gitea', '/api/v1/orgs/MyOrg')
    httpserver.expect_request('/api/v1/users/MyOrg/repos', query_string='page=1').respond_with_json([])
    httpserver.expect_oneshot_request('/api/v1/repos/MyOrg/spring-petclinic').respond_with_data(status=404)
    httpserver.expect_request('/api/v1/repos/MyOrg/spring-petclinic/branches', query_string='page=1').respond_with_json([])
    httpserver.expect_request(
        '/api/v1/orgs/MyOrg/repos',
        method='POST').respond_with_json(
        status=201,
        response_json={
            'id': 42,
            'name': 'spring-petclinic'})
    # Newly created repo at second call
    expect_request(httpserver, 'gitea', '/api/v1/repos/MyOrg/spring-petclinic')

    # httpserver doesn't support KeepAlive, so we need to mock the git clone
    # as already existing bare directory (reuse mechanism) and mock the git
    # push failure
    mock_cloned_repo(httpserver)
    httpserver.expect_request(
        '/MyOrg/spring-petclinic.git/info/refs',
        query_string='service=git-receive-pack',
        method='GET').respond_with_data(
        status=542)

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver)):
        with pytest.raises(GitCommandError):
            git_platforms_synchro.main()

    assert 'Repository does not exist on "to" plaform, create it...' in caplog.text
    assert 'Reusing existing cloned repo ' + get_url_root(httpserver) + '/spring-projects/spring-petclinic.git' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_from_github_to_gitea_repo_create_dry_run(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_github_with_spring_projects(httpserver)

    expect_request(httpserver, 'gitea', '/api/v1/orgs/MyOrg')
    httpserver.expect_request('/api/v1/users/MyOrg/repos', query_string='page=1').respond_with_json([])
    httpserver.expect_oneshot_request('/api/v1/repos/MyOrg/spring-petclinic').respond_with_data(status=404)

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver) + ['--dry-run']):
        git_platforms_synchro.main()

    assert 'Repository does not exist on "to" plaform, create it' in caplog.text
    assert 'Dry-run mode, skipping repository creation and synchronization' in caplog.text


def test_from_github_to_gitea_repo_exist(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_github_with_spring_projects(httpserver)

    # Gitea with "Empty" org
    expect_request(httpserver, 'gitea', '/api/v1/orgs/MyOrg')
    httpserver.expect_request('/api/v1/users/MyOrg/repos', query_string='page=1').respond_with_json([])

    # Empty repo on first call and newly created repo at second call ('empty' value not important in this case)
    expect_request(httpserver, 'gitea', '/api/v1/repos/MyOrg/spring-petclinic', str_to_replace='"empty": false,', str_replacement='"empty": true,')
    httpserver.expect_request('/api/v1/repos/MyOrg/spring-petclinic/branches', query_string='page=1').respond_with_json([])

    # httpserver doesn't support KeepAlive, so we need to mock the git clone
    # as already existing bare directory (reuse mechanism) and mock the git
    # push failure
    mock_cloned_repo(httpserver)
    httpserver.expect_request(
        '/MyOrg/spring-petclinic.git/info/refs',
        query_string='service=git-receive-pack',
        method='GET').respond_with_data(
        status=542)

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver)):
        with pytest.raises(GitCommandError):
            git_platforms_synchro.main()

    assert 'Reusing existing cloned repo ' + get_url_root(httpserver) + '/spring-projects/spring-petclinic.git' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_from_github_to_gitea_sync_real(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    # httpserver doesn't support KeepAlive, so we need to mock the git clone
    # as already existing bare directory (reuse mechanism) and mock the git
    # push failure
    mock_cloned_repo(httpserver)
    httpserver.expect_request(
        '/MyOrg/spring-petclinic.git/info/refs',
        query_string='service=git-receive-pack',
        method='GET').respond_with_data(
        status=542)

    # GitHub with spring-projects
    prepare_github_with_spring_projects(httpserver)

    # Gitea with same repo
    prepare_gitea_with_spring_projects(httpserver, update_commit=True)

    # Remove 'from' credentials to validate pop process
    test_args = get_test_args_github_to_gitea(httpserver)
    test_args.remove('--from-login')
    test_args.remove('foo')
    test_args.remove('--from-password')
    test_args.remove('bar')

    with patch.object(sys, 'argv', test_args):
        with pytest.raises(GitCommandError):
            git_platforms_synchro.main()

    assert 'Reusing existing cloned repo ' + get_url_root(httpserver) + '/spring-projects/spring-petclinic.git' in caplog.text
    assert 'Synchronize branch (with tags)...' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text
    assert "['git', 'push', '--porcelain', '--tags', '--', 'sync-to', 'main:main'" in caplog.text


def test_from_github_to_gitea_sync_dry_run(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    # GitHub with spring-projects
    prepare_github_with_spring_projects(httpserver)

    # Gitea with same repo
    prepare_gitea_with_spring_projects(httpserver, update_commit=True)

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver) + ['--dry-run']):
        git_platforms_synchro.main()

    assert 'Synchronize branch (with tags)...' in caplog.text
    assert 'Dry-run mode, skipping branch synchronization.' in caplog.text
    assert 'Dry-run mode, skipping branch deletion.' not in caplog.text


def test_from_github_to_gitea_sync_dry_run_with_branch_deletion(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    # GitHub with spring-projects
    prepare_github_with_spring_projects(httpserver)

    # Gitea with same repo
    prepare_gitea_with_spring_projects(httpserver, update_commit=True)

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver) + ['--dry-run', '--branches-delete-after-sync', 'springboot*']):
        git_platforms_synchro.main()

    assert 'Synchronize branch (with tags)...' in caplog.text
    assert 'Dry-run mode, skipping branch synchronization.' in caplog.text
    assert 'Dry-run mode, skipping branch deletion.' in caplog.text


def test_from_github_to_gitea_tags_only_real(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    # httpserver doesn't support KeepAlive, so we need to mock the git clone
    # as already existing bare directory (reuse mechanism) and mock the git
    # push failure
    mock_cloned_repo(httpserver)
    httpserver.expect_request(
        '/MyOrg/spring-petclinic.git/info/refs',
        query_string='service=git-receive-pack',
        method='GET').respond_with_data(
        status=542)

    # GitHub with spring-projects
    prepare_github_with_spring_projects(httpserver)

    # Gitea with same repo
    prepare_gitea_with_spring_projects(httpserver, prepare_tags=False)
    httpserver.expect_request('/api/v1/repos/MyOrg/spring-petclinic/tags').respond_with_data('[]')

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver)):
        with pytest.raises(GitCommandError):
            git_platforms_synchro.main()

    assert 'Reusing existing cloned repo ' + get_url_root(httpserver) + '/spring-projects/spring-petclinic.git' in caplog.text
    assert 'All branches already synchronized, do tags only...' in caplog.text
    assert 'The requested URL returned error: 542' in caplog.text


def test_from_github_to_gitea_tags_only_dry_run(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    # GitHub with spring-projects
    prepare_github_with_spring_projects(httpserver)

    # Gitea with same repo
    prepare_gitea_with_spring_projects(httpserver, prepare_tags=False)
    httpserver.expect_request('/api/v1/repos/MyOrg/spring-petclinic/tags').respond_with_data('[]')

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver) + ['--dry-run']):
        git_platforms_synchro.main()

    assert 'Dry-run mode, skipping tags synchronization.' in caplog.text


def test_from_github_to_gitea_all_already_sync(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    # GitHub with spring-projects
    prepare_github_with_spring_projects(httpserver)

    # Gitea with same repo
    prepare_gitea_with_spring_projects(httpserver)

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver)):
        git_platforms_synchro.main()

    assert 'Already synchronized.' in caplog.text
    assert 'Synchronize branch' not in caplog.text
    assert 'All branches already synchronized, do tags only...' not in caplog.text
    assert 'Git Platforms Synchronization finished sucessfully. Repos updated: 0/1. Branches updated: 0/2' in caplog.text


def test_from_github_to_gitea_all_already_sync_woth_branch_deletion(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    # GitHub with spring-projects
    prepare_github_with_spring_projects(httpserver)

    # GitHub branch deletion
    expect_request(httpserver, 'github', '/repos/spring-projects/spring-petclinic/git/ref/heads/springboot3')

    # Gitea with same repo
    prepare_gitea_with_spring_projects(httpserver)

    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver) + ['--branches-delete-after-sync', 'springboot*']):
        git_platforms_synchro.main()

    assert 'Already synchronized.' in caplog.text
    assert 'Synchronize branch' not in caplog.text
    assert 'Deleting branch...' in caplog.text


def test_from_github_to_gitea_tags_diff_sync(httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    # GitHub with spring-projects
    prepare_github_with_spring_projects(httpserver, prepare_tags=False)
    httpserver.expect_request('/repos/spring-projects/spring-petclinic/tags').respond_with_json(
        load_json('tests/http_mocks/github/repos/spring-projects/spring-petclinic/tags-changed.json'))

    # Gitea with same repo
    prepare_gitea_with_spring_projects(httpserver, prepare_tags=False)
    httpserver.expect_request(
        '/api/v1/repos/MyOrg/spring-petclinic/tags',
        query_string='page=1').respond_with_json(load_json('tests/http_mocks/gitea/api/v1/repos/MyOrg/spring-petclinic/tags-changed.json'))
    httpserver.expect_request('/api/v1/repos/MyOrg/spring-petclinic/tags', query_string='page=2').respond_with_json([])

    # Clone will be engaged for tags sync
    with patch.object(sys, 'argv', get_test_args_github_to_gitea(httpserver)):
        with pytest.raises(GitCommandError):
            git_platforms_synchro.main()

    assert 'Already synchronized.' in caplog.text
    assert 'Synchronize branch' not in caplog.text
    assert 'All branches already synchronized, do tags only...' in caplog.text


def test_from_github_to_filesystem(tmp_path, httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_github_with_spring_projects(httpserver, prepare_branches=False, prepare_tags=False)
    httpserver.expect_request('/repos/spring-projects/spring-petclinic/branches').respond_with_json([{
        "name": "main",
        "commit": {
            "sha": "5f5879f1ec02aec551c03da2a66bea03c5b34d97",
            "url": "https://api.github.com/repos/spring-projects/spring-petclinic/commits/5f5879f1ec02aec551c03da2a66bea03c5b34d97"
        },
        "protected": False
    }])
    httpserver.expect_request('/repos/spring-projects/spring-petclinic/tags').respond_with_data('[]')
    mock_cloned_repo(httpserver)

    testargs = ['prog', '--from-url', get_url_root(httpserver), '--from-type', 'GitHub', '--from-login', 'foo', '--from-password', 'bar',
                '--to-url', 'file://' + str(tmp_path), '--to-type', 'file', '--to-login', '', '--to-password', '', '--from-org', 'spring-projects', '--to-org', '', '--repos-include', 'spring-petclinic', '--branches-include', 'main']

    with patch.object(sys, 'argv', testargs):
        git_platforms_synchro.main()

    assert 'Synchronize branch (with tags)...' in caplog.text
    assert not 'Already synchronized.' in caplog.text
    assert not 'All branches already synchronized, do tags only...' in caplog.text

    # Remove sync repo and reexecute, no error because nothing to re-synchronize
    shutil.rmtree(str(tmp_path) + '/spring-petclinic', ignore_errors=True)

    with patch.object(sys, 'argv', testargs):
        git_platforms_synchro.main()

    assert 'Already synchronized.' in caplog.text
    assert not 'All branches already synchronized, do tags only...' in caplog.text


def test_from_filesystem_to_github_already_sync(tmp_path, httpserver: HTTPServer, caplog: pytest.LogCaptureFixture):
    prepare_github_with_spring_projects(httpserver)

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

    with open(str(tmp_path) + '/spring-petclinic.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    mock_cloned_repo(httpserver, dest_path=str(tmp_path) + '/spring-petclinic', origin=str(tmp_path) + '/spring-petclinic')

    testargs = ['prog', '--to-url', get_url_root(httpserver), '--to-type', 'GitHub', '--to-org', 'spring-projects', '--to-login', 'foo', '--to-password', 'bar',
                '--from-url', 'file://' + str(tmp_path), '--from-type', 'file', '--from-login', '', '--from-password', '', '--from-org', '', '--repos-include', 'spring-petclinic', '--branches-include', 'main']

    with patch.object(sys, 'argv', testargs):
        git_platforms_synchro.main()

    assert 'Already synchronized.' in caplog.text
