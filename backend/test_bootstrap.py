import os
from pathlib import Path
from unittest.mock import MagicMock,patch
from bootstrap import initialize

def test_missing_bootstrap_secret_does_not_create_account(monkeypatch):
    monkeypatch.setenv('DATABASE_URL','postgresql://unused')
    monkeypatch.delenv('BOOTSTRAP_ADMIN_PASSWORD',raising=False)
    monkeypatch.setenv('BOOTSTRAP_ADMIN_EMAIL','admin@example.com')
    conn=MagicMock()
    conn.execute.return_value.fetchone.return_value=(True,)
    with patch('bootstrap.psycopg.connect') as connect:
        connect.return_value.__enter__.return_value=conn
        initialize()
    assert not any('INSERT INTO app_users' in str(c) for c in conn.execute.call_args_list)

def test_existing_account_is_not_reset_or_elevated(monkeypatch):
    monkeypatch.setenv('DATABASE_URL','postgresql://unused')
    monkeypatch.setenv('BOOTSTRAP_ADMIN_EMAIL','admin@example.com')
    monkeypatch.setenv('BOOTSTRAP_ADMIN_PASSWORD','Temporary-example')
    conn=MagicMock()
    conn.execute.return_value.fetchone.return_value=(True,)
    with patch('bootstrap.psycopg.connect') as connect:
        connect.return_value.__enter__.return_value=conn
        initialize()
    sql=' '.join(str(c) for c in conn.execute.call_args_list)
    assert 'INSERT INTO app_users' not in sql
    assert 'UPDATE user_passwords' not in sql
    assert 'INSERT INTO user_roles' not in sql
