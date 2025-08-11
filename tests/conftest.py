import pytest
import hashlib
from app import app, db, user_datastore
from sqlalchemy.exc import IntegrityError
import os
import sys

# Add parent directory to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

@pytest.fixture(scope='session', autouse=True)
def configure_app():
    """Configure app for testing before any tests run"""
    app.config.update({
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        'TESTING': True,
        'WTF_CSRF_ENABLED': False,
        'SECURITY_PASSWORD_HASH': 'plaintext',
        'SECURITY_PASSWORD_SALT': 'test-salt',
        'SECURITY_HASHING_SCHEMES': ['plaintext'],
        'SECURITY_DEPRECATED_HASHING_SCHEMES': []
    })
    yield app

@pytest.fixture(scope='module')
def test_client(configure_app):
    """Create test client with initialized database"""
    with app.test_client() as testing_client:
        with app.app_context():
            db.create_all()
            
            # Create test user with hashed email
            hashed_email = hashlib.sha256("test@example.com".encode()).hexdigest()
            try:
                user_datastore.create_user(
                    email=hashed_email,
                    password='password'
                )
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
            
        yield testing_client
        
        # Cleanup
        with app.app_context():
            db.session.remove()
            db.drop_all()

@pytest.fixture
def logged_in_client(test_client):
    """Client with authenticated user"""
    # Remove the nested 'with' block that was causing the error
    response = test_client.post('/login',
                              data={'email': 'test@example.com', 'password': 'password'},
                              follow_redirects=True)
    assert response.status_code == 200  # Verify login succeeded
    return test_client

@pytest.fixture(autouse=True)
def reset_database():
    """Reset database before each test"""
    with app.app_context():
        db.drop_all()
        db.create_all()
        
        # Create fresh test user for each test
        hashed_email = hashlib.sha256("test@example.com".encode()).hexdigest()
        try:
            user_datastore.create_user(
                email=hashed_email,
                password='password'
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
    
    yield
    
    # Final cleanup
    with app.app_context():
        db.session.remove()