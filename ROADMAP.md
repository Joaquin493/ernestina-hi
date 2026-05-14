# Ernestina Hi — Roadmap de Fases

## Fase 1: Cuentas de Vendedores y Multi-tenant  ✅ COMPLETADA
Registro y autenticación multi-usuario. Cada vendedor gestiona sus propias ventas.
- Modelo `User` con roles (admin, vendedor)
- Login con username + contraseña (hash)
- Cada venta pertenece a un usuario
- Vendedores ven solo sus ventas; Admin ve todo
- Comisión individual por vendedor
- UI: login actualizado, gestión de usuarios en admin

## Fase 2: Marketing y Operaciones  ✅ COMPLETADA
- ✅ Generación de QR por venta
- ✅ Generador de flyers imprimibles
- ✅ Botón Compartir (Web Share + WhatsApp)
- ✅ Recordatorios automáticos (job 8 AM + botón WhatsApp)
- ✅ Backup ZIP descargable + backup programado 3 AM

## Fase 3: Tiempo Real y Experiencia Mobile  ✅ COMPLETADA
- ✅ SSE (Server-Sent Events) para tiempo real
- ✅ Escáner QR para ir directo a una venta
- ✅ Notificaciones push (browser Notification API + SSE)
- ✅ PWA offline-first (SW v5 cachea páginas + API)
