"""Explicit authenticated clients for existing learning-rule HTTP tests."""

from skillvoyage.services.accounts import AccountService

TEST_PASSWORD = "synthetic-test-password"


def login_test_admin(client, ctx):
    client.headers.update({"X-SkillVoyage-Request": "1"})
    service = AccountService(ctx.repos.accounts)
    email = "rule-tests@example.test"
    if ctx.repos.accounts.credentials(email) is None:
        service.register(email, "Rule Test Admin", TEST_PASSWORD, "admin")
    response = client.post("/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
