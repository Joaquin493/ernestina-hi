import os
import json
import secrets
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

BASE_DIR = os.path.dirname(__file__)
Base = declarative_base()


class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(200), nullable=False)
    role = Column(String(20), default='vendedor')
    nombre = Column(String(100), default='')
    telefono = Column(String(50), default='')
    email = Column(String(100), default='')
    comision = Column(Integer, default=20)
    created_at = Column(DateTime, default=datetime.utcnow)


class Venta(Base):
    __tablename__ = 'ventas'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=True)
    titulo = Column(String(200), nullable=False)
    fecha = Column(String(10), nullable=False)
    fechaFin = Column(String(10), default='')
    horario = Column(String(100), default='')
    direccion = Column(String(200), default='')
    barrio = Column(String(100), default='')
    mapa = Column(String(500), default='')
    imagen = Column(String(500), default='')
    descripcion = Column(Text, default='')
    categorias = Column(JSON, default=list)
    estado = Column(String(20), default='programada')
    comision = Column(Integer, default=20)
    remitoEnviado = Column(Boolean, default=False)
    duenio_nombre = Column(String(100), default='')
    duenio_telefono = Column(String(50), default='')
    duenio_email = Column(String(100), default='')
    dias = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)


class Producto(Base):
    __tablename__ = 'productos'
    id = Column(Integer, primary_key=True)
    venta_id = Column(Integer, nullable=False)
    nombre = Column(String(200), nullable=False)
    precio = Column(Float, default=0)
    categoria = Column(String(100), default='')
    comprador = Column(String(100), default='')
    contacto = Column(String(100), default='')
    metodoPago = Column(String(50), default='')
    imagen = Column(String(500), default='')
    fechaVenta = Column(String(30), default='')


def init_db():
    engine = create_engine(f'sqlite:///{os.path.join(BASE_DIR, "data", "ernestina.db")}')
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


def migrar_desde_json(session_factory):
    json_path = os.path.join(BASE_DIR, 'data', 'content.json')
    if not os.path.exists(json_path):
        return
    session = session_factory()
    if session.query(Venta).count() > 0:
        session.close()
        return
    with open(json_path, encoding='utf-8') as f:
        data = json.load(f)
    for v in data.get('ventas', []):
        prods = v.pop('productos', [])
        d = v.pop('duenio', {})
        dias = v.pop('dias', [])
        venta = Venta(id=v.get('id'), titulo=v.get('titulo',''), fecha=v.get('fecha',''),
                      fechaFin=v.get('fechaFin',''), horario=v.get('horario',''),
                      direccion=v.get('direccion',''), barrio=v.get('barrio',''),
                      mapa=v.get('mapa',''), imagen=v.get('imagen',''),
                      descripcion=v.get('descripcion',''), categorias=v.get('categorias',[]),
                      estado=v.get('estado','programada'), comision=v.get('comision',20),
                      remitoEnviado=v.get('remitoEnviado',False),
                      duenio_nombre=d.get('nombre',''), duenio_telefono=d.get('telefono',''),
                      duenio_email=d.get('email',''), dias=dias)
        session.add(venta)
        session.flush()
        for p in prods:
            session.add(Producto(venta_id=venta.id, nombre=p.get('nombre',''),
                                 precio=p.get('precio',0), categoria=p.get('categoria',''),
                                 comprador=p.get('comprador',''), contacto=p.get('contacto',''),
                                 metodoPago=p.get('metodoPago',''), imagen=p.get('imagen',''),
                                 fechaVenta=p.get('fechaVenta','')))
    session.commit()
    session.close()
