import os
from unittest.mock import MagicMock, patch
import pytest

# Import your lifecycle module
from cloudgate.offboard import lifecycle


@pytest.fixture
def offboard_context():
    return lifecycle.OffboardContext(
        app="myapp",
        il="env1",
        env="staging",
        jira_ticket="changerequest-1234",
        bucket_name="minio-myapp-env1-staging-db",
        config={
            "apps": "/fake/apps",
            "repos": {"pipeline-infrastructure": {"env1": "pipeline-infra-env1"}},
        },
    )


@patch("cloudgate.offboard.lifecycle.get_gitlab_client")
@patch("cloudgate.offboard.lifecycle.load_yaml")
@patch("cloudgate.offboard.lifecycle.boto3.client")
@patch("cloudgate.offboard.lifecycle.os.path.exists")
@patch("cloudgate.offboard.lifecycle.shutil.rmtree")
@patch("cloudgate.offboard.lifecycle.Repo")
def test_remove_tf_resources_complete_mock(
    mock_repo_cls,
    mock_rmtree,
    mock_exists,
    mock_boto3_client,
    mock_load_yaml,
    mock_get_gitlab_client,
    offboard_context,
):
    # Mock load_yaml to provide fake gitlab token (so get_gitlab_client does not fail)
    mock_load_yaml.return_value = {"gitlab": {"env1": "fake-gitlab-token"}}

    # Mock boto3 S3 client (not directly used here but good to mock for safety)
    mock_s3 = MagicMock()
    mock_boto3_client.return_value = mock_s3

    # Setup mock for repo
    mock_repo = MagicMock()
    mock_repo.is_dirty.return_value = False
    # Pretend branch exists
    mock_repo.heads = {f"{offboard_context.jira_ticket}-offboard-{offboard_context.app}"}
    mock_repo_cls.return_value = mock_repo

    # Setup os.path.exists to simulate terraform product directory present but irsa directory absent
    def exists_side_effect(path):
        if path.endswith(f"terraform/products/{offboard_context.app}"):
            return True
        if path.endswith(f"terraform/products/irsa/s3/{offboard_context.app}"):
            return False
        # Simulate txt file missing
        if path.endswith(f"scripts/minio-irsa-migration/{offboard_context.il}-{offboard_context.env}.txt"):
            return False
        return False

    mock_exists.side_effect = exists_side_effect

    # Mock GitLab client and project
    mock_gitlab_client = MagicMock()
    mock_project = MagicMock()
    mock_gitlab_client.projects.get.return_value = mock_project
    mock_get_gitlab_client.return_value = mock_gitlab_client

    # Mock merge request list and create
    mock_project.mergerequests.list.return_value = []
    mock_project.mergerequests.create.return_value = MagicMock(web_url="http://fake-mr-url")

    # Run the function under test
    lifecycle.remove_tf_resources(offboard_context)

    # Assert terraform directory was removed
    mock_rmtree.assert_called_once()
    removed_path = mock_rmtree.call_args[0][0]
    assert removed_path.endswith(f"terraform/products/{offboard_context.app}")

    # Assert repo staged changes
    mock_repo.git.add.assert_called()
    # Assert signed commit was made with correct message
    expected_commit_msg = f"{offboard_context.jira_ticket}: cloudgate offboarding {offboard_context.app}"
    mock_repo.git.commit.assert_called_with("-S", "-m", expected_commit_msg)
    # Assert branch pushed
    branch_name = f"{offboard_context.jira_ticket}-offboard-{offboard_context.app}"
    mock_repo.git.push.assert_called_with("origin", branch_name)
    # Assert checked out master after completion
    mock_repo.git.checkout.assert_any_call("master")

    # Assert GitLab client and project calls
    mock_get_gitlab_client.assert_called_once_with(offboard_context.il)
    mock_gitlab_client.projects.get.assert_called_once()
    mock_project.mergerequests.create.assert_called_once()