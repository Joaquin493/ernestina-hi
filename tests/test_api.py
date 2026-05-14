import pytest
from fastapi.testclient import TestClient
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from main import app

client = TestClient(app)

def test_home():
    r = client.get('/')
    assert r.status_code == 200
    assert 'Ernestina' in r.text

def test_login_page():
    r = client.get('/login')
    assert r.status_code == 200

def test_admin_page_redirects():
    r = client.get('/admin', follow_redirects=False)
    assert r.status_code == 200

def test_api_auth_wrong():
    r = client.post('/api/auth', json={'password': 'wrong'})
    assert r.status_code == 401

def test_api_auth_ok():
    r = client.post('/api/auth', json={'password': 'admin'})
    assert r.status_code == 200
    assert 'token' in r.json()

def test_api_ventas_no_auth():
    r = client.get('/api/ventas')
    assert r.status_code == 401

def test_api_ventas_with_auth():
    r = client.post('/api/auth', json={'password': 'admin'})
    token = r.json()['token']
    r = client.get('/api/ventas', headers={'Authorization': f'Bearer {token}'})
    assert r.status_code == 200
    assert isinstance(r.json(), list)

def test_create_venta():
    r = client.post('/api/auth', json={'password': 'admin'})
    token = r.json()['token']
    r = client.post('/api/ventas', json={
        'titulo': 'Test Venta', 'fecha': '2026-07-01', 'horario': '10-18',
        'direccion': 'Test 123', 'barrio': 'Test', 'categorias': ['Muebles'],
    }, headers={'Authorization': f'Bearer {token}'})
    assert r.status_code == 201
    data = r.json()
    assert data['titulo'] == 'Test Venta'
    # cleanup
    vid = data['id']
    client.delete(f'/api/ventas/{vid}', headers={'Authorization': f'Bearer {token}'})

def test_dashboard():
    r = client.post('/api/auth', json={'password': 'admin'})
    token = r.json()['token']
    r = client.get('/api/dashboard', headers={'Authorization': f'Bearer {token}'})
    assert r.status_code == 200
    assert 'total_ventas' in r.json()

def test_venta_detail_page():
    r = client.get('/venta/999')
    assert r.status_code == 404

def test_manifest():
    r = client.get('/manifest.json')
    assert r.status_code == 200

def test_sw():
    r = client.get('/sw.js')
    assert r.status_code == 200

def test_send_email_endpoint():
    r = client.post('/api/auth', json={'password': 'admin'})
    token = r.json()['token']
    r = client.post('/api/send-email', json={'to': 'test@test.com', 'subject': 'Test', 'body': 'Test'},
                    headers={'Authorization': f'Bearer {token}'})
    assert r.status_code == 200

def test_upload_no_image():
    r = client.post('/api/auth', json={'password': 'admin'})
    token = r.json()['token']
    r = client.post('/api/upload', json={'image': 'not-an-image'},
                    headers={'Authorization': f'Bearer {token}'})
    assert r.status_code == 400
