from app import app
import pytest

def test_home_route_unauthenticated(test_client):
    """Test redirect when not logged in"""
    response = test_client.get('/', follow_redirects=False)
    assert response.status_code == 302
    assert '/login' in response.location

def test_home_route_authenticated(logged_in_client):
    """Test successful access when logged in"""
    response = logged_in_client.get('/')
    assert response.status_code == 200

def test_login_route(test_client):
    """Test login page accessibility"""
    response = test_client.get('/login')
    assert response.status_code == 200
    assert b'Login' in response.data

def test_valid_login(test_client):
    """Test successful login"""
    response = test_client.post('/login',
                         data={'email': 'test@example.com', 'password': 'password'},
                         follow_redirects=True)
    assert response.status_code == 200

def test_invalid_login(test_client):
    """Test failed login attempt"""
    response = test_client.post('/login',
                         data={'email': 'test@example.com', 'password': 'wrong'},
                         follow_redirects=True)
    # Check for either error message or login form still present
    assert b'Login' in response.data or b'Invalid' in response.data