import pytest
from django.core.management import call_command
from django.test import Client


@pytest.fixture(scope="session", autouse=True)
def seeded_db(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        call_command(
            "seed_patrol",
            orders=800000,
            photos=1200000,
            seed=20261227,
            verbosity=0,
        )
    yield


@pytest.fixture
def staff_client(django_user_model, db):
    client = Client()
    user = django_user_model.objects.create_user(
        username="verifier-staff", password="verifier-only", is_staff=True
    )
    client.force_login(user)
    return client


@pytest.fixture
def regular_client(django_user_model, db):
    client = Client()
    user = django_user_model.objects.create_user(
        username="verifier-regular", password="verifier-only", is_staff=False
    )
    client.force_login(user)
    return client
