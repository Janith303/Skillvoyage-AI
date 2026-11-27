"""Explicit authenticated clients for existing learning-rule HTTP tests."""

from skillvoyage.services.accounts import AccountService

TEST_PASSWORD = "synthetic-test-password"


def login_test_guide(client, ctx, worker_id=None):
    client.headers.update({"X-SkillVoyage-Request": "1"})
    service = AccountService(ctx.repos.accounts)
    email = "guide-tests@example.test"
    if ctx.repos.accounts.credentials(email) is None:
        workers = ctx.repos.workers.list_all()
        worker = next((w for w in workers if w.name == "Your worker profile"), None)
        target = worker_id or (worker.id if worker else workers[0].id if workers else None)
        name = ctx.repos.workers.get(target).name if target else "Rule Test Guide"
        user = service.register(email, name, TEST_PASSWORD, "guide")
        if target:
            ctx.repos.accounts.link_worker(user.id, target)
    response = client.post(
        "/auth/login", json={"email": email, "password": TEST_PASSWORD, "role": "guide"}
    )
    assert response.status_code == 200, response.text


def login_test_tourist(client, ctx=None):
    client.headers.update({"X-SkillVoyage-Request": "1"})
    email = "tourist-tests@example.test"
    if ctx is None:
        response = client.post(
            "/auth/signup",
            json={
                "email": email,
                "name": "Test Traveller",
                "password": TEST_PASSWORD,
                "role": "tourist",
            },
        )
        if response.status_code == 200:
            return
    elif ctx.repos.accounts.credentials(email) is None:
        AccountService(ctx.repos.accounts).register(
            email, "Test Traveller", TEST_PASSWORD, "tourist"
        )
    response = client.post("/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
