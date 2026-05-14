import os
import json
import shutil
import base64
import hashlib
import secrets
import asyncio
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path

import jwt
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy import create_engine, func, text
from sqlalchemy.orm import sessionmaker, Session

from models import Base, Venta, Producto, User

BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / 'data' / 'content.json'
DB_PATH = BASE_DIR / 'data' / 'ernestina.db'
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin')
JWT_SECRET = os.environ.get('JWT_SECRET', 'eh-secret-key-change-in-prod')
SMTP_HOST = os.environ.get('SMTP_HOST', '')
SMTP_PORT = int(os.environ.get('SMTP_PORT', '587'))
SMTP_USER = os.environ.get('SMTP_USER', '')
SMTP_PASS = os.environ.get('SMTP_PASS', '')
SMTP_FROM = os.environ.get('SMTP_FROM', 'ernestinahi@gmail.com')

# ── Password ──
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.sha256((salt + password).encode()).hexdigest()
    return f'{salt}${h}'

def verify_password(password: str, stored: str) -> bool:
    if '$' not in stored:
        return stored == password  # plaintext fallback for legacy
    salt, h = stored.split('$', 1)
    return hashlib.sha256((salt + password).encode()).hexdigest() == h


# ── DB ──
engine = create_engine(f'sqlite:///{DB_PATH}')
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def migrate_db():
    """Add missing columns to existing tables."""
    db = SessionLocal()
    try:
        # Add user_id to ventas if missing
        cols = [c[1] for c in db.execute(text("PRAGMA table_info(ventas)")).fetchall()]
        if 'user_id' not in cols:
            db.execute(text("ALTER TABLE ventas ADD COLUMN user_id INTEGER REFERENCES users(id)"))
            db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()

def init_default_users():
    """Create default admin user if no users exist."""
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            admin = User(username='admin', password_hash=hash_password(os.environ.get('ADMIN_PASSWORD', 'admin')),
                         role='admin', nombre='Administrador', comision=0)
            db.add(admin)
            db.commit()
    finally:
        db.close()

# ── Static content ──
def load_static():
    with open(DATA_FILE, encoding='utf-8') as f:
        return json.load(f)

# ── JWT ──
def create_token(user: User):
    exp = datetime.utcnow() + timedelta(days=30)
    return jwt.encode({'user_id': user.id, 'username': user.username, 'role': user.role, 'exp': exp}, JWT_SECRET, algorithm='HS256')

def decode_token(token: str):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
    except jwt.PyJWTError:
        return None

# ── i18n ──
TRANSLATIONS = {
    'es': {
        'hero_title': 'Cada casa cuenta una historia.',
        'hero_sub': 'Encontrá la tuya.',
        'hero_desc': 'Ventas de garaje en Mendoza.',
        'btn_ventas': 'Ver próximas ventas',
        'btn_ventas': 'Explorar ventas',
        'section_ventas': 'Próximas Ventas de Garaje',
        'section_como': '¿Cómo funciona?',
        'section_vaciamos': '¿Necesitás vaciar una casa?',
        'section_galeria': 'Galería de Tesoros',
        'section_testimonios': 'Historias de nuestra comunidad',
        'section_suscripcion': 'Enterate primero de cada venta',
        'no_ventas': 'No hay ventas programadas aún',
        'como_llegar': 'Cómo llegar',
        'total': 'Total',
        'productos': 'artículos',
        'comision': 'comisión',
        'dom': 'Dom', 'lun': 'Lun', 'mar': 'Mar', 'mie': 'Mié', 'jue': 'Jue', 'vie': 'Vie', 'sab': 'Sáb',
        'liquidacion': 'Liquidación',
        'enviar_remito': 'Enviar remito',
        'admin_title': 'Panel de Administración',
        'nueva_venta': 'Nueva Venta',
        'iniciar': 'Iniciar',
        'finalizar': 'Finalizar',
        'editar': 'Editar',
        'guardar': 'Guardar',
        'cancelar': 'Cancelar',
        'agregar': 'Agregar',
        'buscar': 'Buscar',
        'producto_nombre': 'Nombre del artículo',
        'producto_precio': 'Precio',
        'comprador': 'Comprador',
        'contacto': 'Contacto',
        'metodo_pago': 'Medio de pago',
        'login_title': 'Iniciar sesión',
        'login_btn': 'Ingresar',
        'login_error': 'Contraseña incorrecta',
    },
    'en': {
        'hero_title': 'Every house tells a story.',
        'hero_sub': 'Find yours.',
        'hero_desc': 'Garage sales in Mendoza.',
        'btn_ventas': 'See upcoming sales',
        'btn_subastas': 'Explore sales',
        'section_ventas': 'Upcoming Garage Sales',
        'section_como': 'How it works?',
        'section_vaciamos': 'Need to empty a house?',
        'section_galeria': 'Treasure Gallery',
        'section_testimonios': 'Community Stories',
        'section_suscripcion': 'Be the first to know',
        'no_ventas': 'No upcoming sales yet',
        'como_llegar': 'Get directions',
        'total': 'Total',
        'productos': 'items',
        'comision': 'commission',
        'dom': 'Sun', 'lun': 'Mon', 'mar': 'Tue', 'mie': 'Wed', 'jue': 'Thu', 'vie': 'Fri', 'sab': 'Sat',
        'liquidacion': 'Liquidation',
        'enviar_remito': 'Send receipt',
        'admin_title': 'Admin Panel',
        'nueva_venta': 'New Sale',
        'iniciar': 'Start',
        'finalizar': 'Finish',
        'editar': 'Edit',
        'guardar': 'Save',
        'cancelar': 'Cancel',
        'agregar': 'Add',
        'buscar': 'Search',
        'producto_nombre': 'Product name',
        'producto_precio': 'Price',
        'comprador': 'Buyer',
        'contacto': 'Contact',
        'metodo_pago': 'Payment method',
        'login_title': 'Sign in',
        'login_btn': 'Enter',
        'login_error': 'Wrong password',
    },
}
LANG_DEFAULT = 'es'

def t(key: str, lang: str = 'es') -> str:
    return TRANSLATIONS.get(lang, {}).get(key, TRANSLATIONS['es'].get(key, key))

# ── Email ──
async def send_email(to: str, subject: str, body: str):
    if not SMTP_HOST:
        return
    try:
        import aiosmtplib
        msg = f'From: {SMTP_FROM}\r\nTo: {to}\r\nSubject: {subject}\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{body}'
        await aiosmtplib.send(msg, hostname=SMTP_HOST, port=SMTP_PORT,
                              username=SMTP_USER, password=SMTP_PASS, use_tls=SMTP_PORT == 465)
    except Exception as e:
        print(f'Email error: {e}')

# ── SSE events ──
class EventManager:
    def __init__(self):
        self._clients: list[asyncio.Queue] = []

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._clients.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        if q in self._clients:
            self._clients.remove(q)

    async def broadcast(self, event: str, data: dict):
        msg = f'event: {event}\ndata: {json.dumps(data, default=str)}\n\n'
        dead = []
        for q in self._clients:
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                dead.append(q)
        for q in dead:
            self.unsubscribe(q)

events = EventManager()


# ── App ──
app = FastAPI(title='Ernestina Hi', docs_url='/docs', redoc_url=None)
templates = Jinja2Templates(directory=str(BASE_DIR / 'templates'))

# Static files
for d in ['static', 'uploads']:
    p = BASE_DIR / d
    p.mkdir(exist_ok=True)
    app.mount(f'/{d}', StaticFiles(directory=str(p)), name=d)


# ── Venta helpers ──
def venta_to_dict(v: Venta, db: Session):
    productos = db.query(Producto).filter(Producto.venta_id == v.id).all()
    user = db.query(User).filter(User.id == v.user_id).first() if v.user_id else None
    return {
        'id': v.id, 'titulo': v.titulo, 'fecha': v.fecha, 'fechaFin': v.fechaFin or '',
        'horario': v.horario or '', 'direccion': v.direccion or '', 'barrio': v.barrio or '',
        'mapa': v.mapa or '', 'imagen': v.imagen or '', 'descripcion': v.descripcion or '',
        'categorias': v.categorias or [], 'estado': v.estado, 'comision': v.comision or 20,
        'remitoEnviado': v.remitoEnviado or False, 'user_id': v.user_id,
        'usuario': user and {'id': user.id, 'nombre': user.nombre, 'username': user.username},
        'duenio': {'nombre': v.duenio_nombre or '', 'telefono': v.duenio_telefono or '', 'email': v.duenio_email or ''},
        'dias': v.dias or [],
        'productos': [{'id': p.id, 'nombre': p.nombre, 'precio': p.precio,
                       'categoria': p.categoria, 'comprador': p.comprador,
                       'contacto': p.contacto, 'metodoPago': p.metodoPago,
                       'imagen': p.imagen, 'fechaVenta': p.fechaVenta} for p in productos],
    }


# ── Auth middleware ──
@app.middleware('http')
async def auth_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith('/api/') and path not in ('/api/auth', '/api/login') and not any(path.endswith(x) for x in ('/qr', '/download')):
        auth = request.headers.get('Authorization', '')
        if auth.startswith('Bearer '):
            payload = decode_token(auth[7:])
            if payload:
                request.state.role = payload.get('role', 'admin')
                request.state.user_id = payload.get('user_id')
                request.state.username = payload.get('username')
                return await call_next(request)
        return JSONResponse({'error': 'No autorizado'}, 401)
    return await call_next(request)


# ── SSE endpoint ──
@app.get('/api/events')
async def sse_events(request: Request):
    if getattr(request.state, 'role', None) is None:
        return JSONResponse({'error': 'No autorizado'}, 401)
    q = events.subscribe()
    async def event_stream():
        try:
            while True:
                msg = await q.get()
                yield msg
        except asyncio.CancelledError:
            pass
        finally:
            events.unsubscribe(q)
    return StreamingResponse(event_stream(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-cache', 'Connection': 'keep-alive'})


# ── Pages ──
@app.get('/')
async def home(request: Request, lang: str = 'es'):
    data = load_static()
    db = next(get_db())
    ventas = [venta_to_dict(v, db) for v in db.query(Venta).order_by(Venta.fecha).all()]
    db.close()
    return templates.TemplateResponse('index.html', {
        'request': request, 'data': data, 'ventas': ventas,
        't': lambda k: t(k, lang), 'lang': lang,
    })

@app.get('/venta/{vid}')
async def venta_detail(request: Request, vid: int, lang: str = 'es'):
    data = load_static()
    db = next(get_db())
    v = db.query(Venta).filter(Venta.id == vid).first()
    db.close()
    if not v:
        raise HTTPException(404)
    db2 = next(get_db())
    try:
        return templates.TemplateResponse('venta.html', {
            'request': request, 'data': data, 'venta': venta_to_dict(v, db2),
            't': lambda k: t(k, lang), 'lang': lang,
        })
    finally:
        db2.close()

@app.get('/venta/{vid}/flyer')
async def venta_flyer(request: Request, vid: int, lang: str = 'es'):
    data = load_static()
    db = next(get_db())
    v = db.query(Venta).filter(Venta.id == vid).first()
    if not v:
        db.close()
        raise HTTPException(404)
    try:
        return templates.TemplateResponse('flyer.html', {
            'request': request, 'data': data, 'venta': venta_to_dict(v, db),
            't': lambda k: t(k, lang), 'lang': lang,
            'base_url': str(request.base_url).rstrip('/'),
        })
    finally:
        db.close()

@app.get('/dashboard')
async def dashboard_page(request: Request, lang: str = 'es'):
    data = load_static()
    return templates.TemplateResponse('dashboard.html', {
        'request': request, 'data': data,
        't': lambda k: t(k, lang), 'lang': lang,
    })

@app.get('/login', response_class=HTMLResponse)
async def login_page(request: Request, next: str = '/admin', lang: str = 'es'):
    return templates.TemplateResponse('login.html', {'request': request, 'next': next, 't': lambda k: t(k, lang), 'lang': lang})

@app.get('/admin', response_class=HTMLResponse)
async def admin_page(request: Request, lang: str = 'es'):
    return templates.TemplateResponse('admin.html', {'request': request, 't': lambda k: t(k, lang), 'lang': lang})

# ── PWA ──
@app.get('/manifest.json')
async def manifest():
    return JSONResponse({'name': 'Ernestina Hi Admin', 'short_name': 'EH Admin',
        'start_url': '/admin', 'display': 'standalone', 'background_color': '#fff7ed', 'theme_color': '#ea580c',
        'icons': [{'src': '/static/eh-icon.svg', 'sizes': '192x192', 'type': 'image/svg+xml'}]})

@app.get('/sw.js')
async def sw():
    from fastapi.responses import Response
    return Response(content='const C="eh-v5";self.addEventListener("install",e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(["/","/admin","/login","/dashboard","/manifest.json"])))});self.addEventListener("fetch",e=>{e.respondWith(fetch(e.request).then(r=>caches.open(C).then(c=>{if(!e.request.url.includes("/api/"))c.put(e.request,r.clone());return r})).catch(()=>caches.match(e.request).then(r=>r||caches.match("/"))))});self.addEventListener("activate",e=>{e.waitUntil(Promise.all([self.clients.claim(),caches.keys().then(ks=>Promise.all(ks.map(k=>k!=C&&caches.delete(k))))]))})',
        media_type='application/javascript')


# ── API Auth ──
class AuthReq(BaseModel):
    username: str = ''
    password: str

@app.post('/api/auth')
async def api_auth(body: AuthReq, db: Session = Depends(get_db)):
    # Try user-based login
    if body.username:
        user = db.query(User).filter(User.username == body.username).first()
        if user and verify_password(body.password, user.password_hash):
            return {'token': create_token(user), 'user': {'id': user.id, 'username': user.username, 'role': user.role, 'nombre': user.nombre}}
    # Fallback: master admin password (backward compat)
    if body.password == ADMIN_PASSWORD:
        user = db.query(User).filter(User.role == 'admin').first()
        if not user:
            user = User(username='admin', password_hash=hash_password(ADMIN_PASSWORD), role='admin', nombre='Administrador', comision=0)
            db.add(user); db.commit(); db.refresh(user)
        return {'token': create_token(user), 'user': {'id': user.id, 'username': user.username, 'role': 'admin', 'nombre': user.nombre}}
    raise HTTPException(401, 'Contraseña incorrecta')


# ── API Users ──
@app.get('/api/users')
async def get_users(request: Request, db: Session = Depends(get_db)):
    if getattr(request.state, 'role', None) != 'admin':
        raise HTTPException(403)
    users = db.query(User).all()
    return [{'id': u.id, 'username': u.username, 'role': u.role, 'nombre': u.nombre,
             'telefono': u.telefono, 'email': u.email, 'comision': u.comision} for u in users]

@app.post('/api/users')
async def create_user(request: Request, body: dict, db: Session = Depends(get_db)):
    if getattr(request.state, 'role', None) != 'admin':
        raise HTTPException(403)
    if db.query(User).filter(User.username == body.get('username', '')).first():
        raise HTTPException(400, 'El usuario ya existe')
    user = User(username=body.get('username', ''), password_hash=hash_password(body.get('password', 'cambiame')),
                role=body.get('role', 'vendedor'), nombre=body.get('nombre', ''),
                telefono=body.get('telefono', ''), email=body.get('email', ''),
                comision=body.get('comision', 20))
    db.add(user); db.commit(); db.refresh(user)
    return {'id': user.id, 'username': user.username, 'role': user.role, 'nombre': user.nombre}

@app.put('/api/users/{uid}')
async def update_user(uid: int, request: Request, body: dict, db: Session = Depends(get_db)):
    if getattr(request.state, 'role', None) != 'admin':
        raise HTTPException(403)
    user = db.query(User).filter(User.id == uid).first()
    if not user: raise HTTPException(404)
    for f in ('nombre', 'role', 'telefono', 'email', 'comision'):
        if f in body: setattr(user, f, body[f])
    if body.get('password'):
        user.password_hash = hash_password(body['password'])
    db.commit()
    return {'ok': True}

@app.delete('/api/users/{uid}')
async def delete_user(uid: int, request: Request, db: Session = Depends(get_db)):
    if getattr(request.state, 'role', None) != 'admin':
        raise HTTPException(403)
    if uid == getattr(request.state, 'user_id', None):
        raise HTTPException(400, 'No puedes eliminarte a ti mismo')
    db.query(User).filter(User.id == uid).delete()
    db.commit()
    return {'ok': True}


# ── API Dashboard ──
@app.get('/api/dashboard')
async def api_dashboard(request: Request, db: Session = Depends(get_db)):
    base = db.query(Venta)
    if getattr(request.state, 'role', None) == 'vendedor':
        uid = getattr(request.state, 'user_id', None)
        base = base.filter(Venta.user_id == uid)
    total_ventas = base.count()
    activas = base.filter(Venta.estado == 'activa').count()
    finalizadas = base.filter(Venta.estado == 'finalizada').count()
    ids = [v.id for v in base.all()]
    total_vendido = db.query(func.sum(Producto.precio)).filter(Producto.venta_id.in_(ids)).scalar() or 0 if ids else 0
    items_vendidos = db.query(Producto).filter(Producto.venta_id.in_(ids)).count() if ids else 0
    comision_total = sum(
        (p.precio or 0) * (v.comision or 20) / 100
        for v in base.all()
        for p in db.query(Producto).filter(Producto.venta_id == v.id).all()
    )
    return {
        'total_ventas': total_ventas, 'activas': activas, 'finalizadas': finalizadas,
        'total_vendido': round(total_vendido, 2), 'items_vendidos': items_vendidos,
        'comision_total': round(comision_total, 2),
    }


# ── API QR ──
@app.get('/api/ventas/{vid}/qr')
async def venta_qr(vid: int, request: Request):
    base = str(request.base_url).rstrip('/')
    url = urllib.parse.quote(f'{base}/venta/{vid}', safe='')
    return RedirectResponse(f'https://api.qrserver.com/v1/create-qr-code/?size=400x400&data={url}')


# ── API Ventas ──
@app.get('/api/ventas')
async def get_ventas(request: Request, db: Session = Depends(get_db)):
    q = db.query(Venta)
    if getattr(request.state, 'role', None) == 'vendedor':
        q = q.filter(Venta.user_id == getattr(request.state, 'user_id', None))
    return [venta_to_dict(v, db) for v in q.order_by(Venta.fecha.desc()).all()]

@app.get('/api/ventas/{vid}')
async def get_venta(vid: int, db: Session = Depends(get_db)):
    v = db.query(Venta).filter(Venta.id == vid).first()
    if not v:
        raise HTTPException(404)
    return venta_to_dict(v, db)

@app.post('/api/ventas')
async def create_venta(request: Request, body: dict, db: Session = Depends(get_db)):
    d = body.get('duenio', {})
    v = Venta(titulo=body.get('titulo',''), fecha=body.get('fecha',''),
              fechaFin=body.get('fechaFin',''), horario=body.get('horario',''),
              direccion=body.get('direccion',''), barrio=body.get('barrio',''),
              mapa=body.get('mapa',''), imagen=body.get('imagen',''),
              descripcion=body.get('descripcion',''), categorias=body.get('categorias',[]),
              estado=body.get('estado','programada'), comision=body.get('comision',20),
              remitoEnviado=body.get('remitoEnviado',False),
              duenio_nombre=d.get('nombre',''), duenio_telefono=d.get('telefono',''),
              duenio_email=d.get('email',''), dias=body.get('dias',[]),
              user_id=body.get('user_id') or getattr(request.state, 'user_id', None))
    db.add(v); db.commit(); db.refresh(v)
    await events.broadcast('venta', {'action': 'create', 'id': v.id})
    return JSONResponse(venta_to_dict(v, db), 201)


@app.put('/api/ventas/{vid}')
async def update_venta(vid: int, body: dict, db: Session = Depends(get_db)):
    v = db.query(Venta).filter(Venta.id == vid).first()
    if not v: raise HTTPException(404)
    d = body.get('duenio', {})
    for field in ('titulo','fecha','fechaFin','horario','direccion','barrio','mapa','imagen','descripcion','estado'):
        if field in body: setattr(v, field, body[field])
    if 'categorias' in body: v.categorias = body['categorias']
    if 'comision' in body: v.comision = body['comision']
    if 'remitoEnviado' in body: v.remitoEnviado = body['remitoEnviado']
    if 'dias' in body: v.dias = body['dias']
    v.duenio_nombre = d.get('nombre', v.duenio_nombre)
    v.duenio_telefono = d.get('telefono', v.duenio_telefono)
    v.duenio_email = d.get('email', v.duenio_email)
    db.commit(); db.refresh(v)
    await events.broadcast('venta', {'action': 'update', 'id': vid})
    return venta_to_dict(v, db)


@app.put('/api/ventas/{vid}/estado')
async def update_estado(vid: int, body: dict, db: Session = Depends(get_db)):
    v = db.query(Venta).filter(Venta.id == vid).first()
    if not v: raise HTTPException(404)
    v.estado = body.get('estado', v.estado)
    db.commit()
    await events.broadcast('venta', {'action': 'estado', 'id': vid, 'estado': v.estado})
    return {'ok': True}


@app.delete('/api/ventas/{vid}')
async def delete_venta(vid: int, db: Session = Depends(get_db)):
    db.query(Producto).filter(Producto.venta_id == vid).delete()
    db.query(Venta).filter(Venta.id == vid).delete()
    db.commit()
    await events.broadcast('venta', {'action': 'delete', 'id': vid})
    return {'ok': True}


# ── API Productos ──
@app.post('/api/ventas/{vid}/productos')
async def add_producto(vid: int, body: dict, db: Session = Depends(get_db)):
    if not db.query(Venta).filter(Venta.id == vid).first():
        raise HTTPException(404)
    p = Producto(venta_id=vid, nombre=body.get('nombre',''), precio=body.get('precio',0),
                 categoria=body.get('categoria',''), comprador=body.get('comprador',''),
                 contacto=body.get('contacto',''), metodoPago=body.get('metodoPago',''),
                 imagen=body.get('imagen',''), fechaVenta=body.get('fechaVenta',''))
    db.add(p); db.commit(); db.refresh(p)
    await events.broadcast('producto', {'action': 'create', 'venta_id': vid, 'id': p.id})
    return JSONResponse({'id': p.id, 'nombre': p.nombre, 'precio': p.precio,
                         'categoria': p.categoria, 'comprador': p.comprador,
                         'contacto': p.contacto, 'metodoPago': p.metodoPago}, 201)


@app.delete('/api/ventas/{vid}/productos/{pid}')
async def delete_producto(vid: int, pid: int, db: Session = Depends(get_db)):
    db.query(Producto).filter(Producto.id == pid, Producto.venta_id == vid).delete()
    db.commit()
    await events.broadcast('producto', {'action': 'delete', 'venta_id': vid, 'id': pid})
    return {'ok': True}

@app.get('/api/seller/productos')
async def seller_productos(request: Request, db: Session = Depends(get_db)):
    if getattr(request.state, 'role', None) != 'seller':
        raise HTTPException(403)
    return db.query(Producto).all()


# ── API Upload ──
class UploadReq(BaseModel):
    image: str

@app.post('/api/upload')
async def upload_image(body: UploadReq):
    img = body.image
    if not img.startswith('data:image'):
        raise HTTPException(400)
    ext = img.split(';')[0].split('/')[-1]
    if ext not in ('png','jpg','jpeg','gif','webp'): ext = 'png'
    name = f'upload_{int(datetime.now().timestamp())}.{ext}'
    raw = base64.b64decode(img.split(',')[1])
    (BASE_DIR / 'uploads' / name).write_bytes(raw)
    return {'url': f'/uploads/{name}'}

@app.post('/api/send-email')
async def api_send_email(body: dict):
    await send_email(body.get('to',''), body.get('subject',''), body.get('body',''))
    return {'ok': True}


# ── API Recordatorio ──
@app.post('/api/ventas/{vid}/recordatorio')
async def enviar_recordatorio(vid: int, db: Session = Depends(get_db)):
    v = db.query(Venta).filter(Venta.id == vid).first()
    if not v:
        raise HTTPException(404)
    tel = v.duenio_telefono or '5492612345678'
    fec = v.dias[0]['fecha'] if v.dias else v.fecha
    hor = v.dias[0]['horario'] if v.dias else v.horario
    msg = f'📢 Recordatorio: tu venta "{v.titulo}" es el {fec} {hor} en {v.barrio}, {v.direccion}.'
    return {'ok': True, 'whatsapp': f'https://wa.me/{tel}?text={urllib.parse.quote(msg)}'}


# ── API Backup ──
@app.post('/api/backup')
async def create_backup():
    bk_dir = BASE_DIR / 'backups'
    bk_dir.mkdir(exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    if DB_PATH.exists():
        shutil.copyfile(DB_PATH, bk_dir / f'ernestina_{ts}.db')
    return {'ok': True, 'file': f'ernestina_{ts}.db'}

@app.get('/api/backup/download')
async def download_backup():
    import io, zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        if DB_PATH.exists():
            zf.write(DB_PATH, 'ernestina.db')
        up = BASE_DIR / 'uploads'
        if up.exists():
            for f in up.iterdir():
                zf.write(f, f'uploads/{f.name}')
    buf.seek(0)
    from fastapi.responses import Response
    return Response(content=buf.read(), media_type='application/zip',
                    headers={'Content-Disposition': f'attachment; filename=ernestina_backup_{datetime.now().strftime("%Y%m%d")}.zip'})


# ── Background tasks ──
def auto_backup():
    try:
        import urllib.request
        db2 = SessionLocal()
        admin = db2.query(User).filter(User.role == 'admin').first()
        db2.close()
        if not admin:
            return
        token = create_token(admin)
        req = urllib.request.Request('http://localhost:8080/api/backup',
            headers={"Authorization": f"Bearer {token}"})
        urllib.request.urlopen(req)
    except Exception:
        pass

def auto_recordatorios():
    """Check for sales happening tomorrow and log reminders."""
    try:
        db = SessionLocal()
        manana = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        ventas = db.query(Venta).filter(Venta.estado.in_(['activa', 'programada'])).all()
        for v in ventas:
            dias = v.dias or []
            fechas = [d['fecha'] for d in dias] if dias else [v.fecha]
            if manana in fechas:
                print(f'Recordatorio: "{v.titulo}" mañana en {v.barrio}')
                if SMTP_HOST and v.duenio_email:
                    asyncio.run(send_email(v.duenio_email, f'Recordatorio: {v.titulo}',
                        f'Hola! Te recordamos que tu venta "{v.titulo}" es mañana en {v.barrio}, {v.direccion}.'))
        db.close()
    except Exception as e:
        print(f'Recordatorio error: {e}')

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    scheduler = BackgroundScheduler()
    scheduler.add_job(auto_backup, 'cron', hour=3, minute=0)
    scheduler.add_job(auto_recordatorios, 'cron', hour=8, minute=0)
    scheduler.start()
except Exception:
    pass


# ── Startup ──
migrate_db()
init_default_users()


if __name__ == '__main__':
    import uvicorn
    print(f'Servidor: http://localhost:8080')
    print(f'Admin:    http://localhost:8080/admin')
    print(f'Dashboard: http://localhost:8080/dashboard')
    print(f'Password: {ADMIN_PASSWORD}')
    print(f'JWT: persistente (no se pierde al reiniciar)')
    print(f'Email: {"configurado" if SMTP_HOST else "no configurado (usa mailto:)"}')
    print(f'Backup automático: 3:00 AM')
    uvicorn.run(app, host='0.0.0.0', port=8080)
