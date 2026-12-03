-- =====================================================================
-- SIG-LCQ: datos de ejemplo ficticios para pruebas y demostracion.
-- Ejecutar despues de schema.sql.
-- Contrasena temporal para todas las cuentas de ejemplo: Temporal2026
-- =====================================================================
USE sig_lcq;

INSERT INTO periodos (id_periodo, nombre, fecha_inicio, fecha_fin) VALUES
    (1, 'Periodo Ejemplo A', '2026-01-12', '2026-05-29');

INSERT INTO carreras (id_carrera, nombre) VALUES
    (1, 'Ing. Industrial'),
    (2, 'Ing. Quimica'),
    (3, 'Ing. en Sistemas'),
    (4, 'Ing. Ambiental');

INSERT INTO familias_practica (id_familia, nombre) VALUES
    ('IQ_IA', 'Quimica Inorganica'),
    ('IE_IEM_ISC', 'Quimica General'),
    ('II', 'Quimica Aplicada'),
    ('IGE', 'Fundamentos de Quimica');

INSERT INTO asignaturas (id_asignatura, clave, nombre, id_familia) VALUES
    (1, 'QUI-101', 'Quimica General', 'IE_IEM_ISC'),
    (2, 'QUI-102', 'Quimica Inorganica', 'IQ_IA'),
    (3, 'QUI-103', 'Quimica Aplicada', 'II'),
    (4, 'QUI-104', 'Fundamentos de Quimica', 'IGE');

INSERT INTO usuarios (id_usuario, nombre, usuario, password_hash, rol, debe_cambiar_password, activo) VALUES
    (1, 'Administrador de Ejemplo', 'admin', 'pbkdf2_sha256$120000$18a518d1b0384ec0a7965888e94862a7$835c63c4dae22a0f93e636c79f2c9392b1ee891095fc68dfafadc77bd5dcb825', 'Responsable', 1, 1),
    (2, 'Docente Demo', 'docente1', 'pbkdf2_sha256$120000$ff4f075e40158679dd5efb66af5e4b28$e948911b8e2d3506c6bb44cbee23a4031bddacedc61ee89a0c108ba07cc55c7c', 'Docente', 1, 1),
    (3, 'Residente Demo', 'residente1', 'pbkdf2_sha256$120000$83cc6f0758ff2a86148b0c32ccb0f716$9a86a8644242aa83a572e3a07421da6f791338c03690bbc5e2a8419a759b0643', 'Residente', 1, 1),
    (4, 'Alumno Demo', 'alumno1', 'pbkdf2_sha256$120000$700096ae6d2045cae365d73c59ca76b4$864663b7c0acaafa91536adef869e4a06b947600bad5f27078ddcb735e840bda', 'Alumno', 1, 1);

INSERT INTO docentes (id_usuario, titulo) VALUES
    (1, 'Ing.'),
    (2, 'Mtro.');

INSERT INTO grupos (id_grupo, id_periodo, id_asignatura, id_carrera, id_docente, letra) VALUES
    (1, 1, 1, 3, 2, 'A'),
    (2, 1, 2, 2, 2, 'B'),
    (3, 1, 3, 1, 1, 'A');

INSERT INTO horario_clases (id_horario, id_grupo, dia, hora_inicio, hora_fin) VALUES
    (1, 1, 'Lunes', '08:00:00', '10:00:00'),
    (2, 2, 'Miércoles', '10:00:00', '12:00:00'),
    (3, 3, 'Viernes', '12:00:00', '14:00:00');

INSERT INTO semanas (id_semana, id_periodo, numero, fecha_inicio, fecha_fin, tipo) VALUES
    (1, 1, 1, '2026-01-12', '2026-01-16', 'Normal'),
    (2, 1, 2, '2026-01-19', '2026-01-23', 'Normal'),
    (3, 1, 3, '2026-01-26', '2026-01-30', 'Suspensión');

INSERT INTO programa_temas (id_programa, id_semana, id_familia, tema) VALUES
    (1, 1, NULL, 'Reglamento de seguridad y reconocimiento de material'),
    (2, 2, 'IE_IEM_ISC', 'Medicion de volumen y densidad'),
    (3, 2, 'IQ_IA', 'Enlace quimico y conductividad'),
    (4, 3, NULL, 'Suspension de actividades');

INSERT INTO ubicaciones (id_ubicacion, nombre) VALUES
    (1, 'Almacen principal'),
    (2, 'Area de trabajo'),
    (3, 'Cuarto de reactivos');

INSERT INTO categorias (id_categoria, nombre, tipo) VALUES
    (1, 'Vidrio', 'Material'),
    (2, 'Metal', 'Material'),
    (3, 'Porcelana', 'Material'),
    (4, 'Plástico', 'Material'),
    (5, 'Eléctrico', 'Material'),
    (6, 'Equipo', 'Equipo'),
    (7, 'Reactivo', 'Reactivo');

INSERT INTO mesas_trabajo (id_mesa, numero, descripcion, largo_m, ancho_m) VALUES
    (1, 1, 'Mesa de trabajo 1 con tarja', 3.50, 1.10),
    (2, 2, 'Mesa de trabajo 2 con tarja', 3.50, 1.10),
    (3, 3, 'Mesa de trabajo 3 con tarja', 3.50, 1.10);

INSERT INTO articulos (id_articulo, nombre, id_categoria, id_ubicacion, cantidad, stock_minimo, estado, observaciones) VALUES
    (1, 'Vaso de precipitado 250 ml', 1, 1, 24, 5, 'Bueno', 'Material de vidrio de uso general'),
    (2, 'Matraz Erlenmeyer 250 ml', 1, 1, 18, 5, 'Bueno', NULL),
    (3, 'Soporte universal metalico', 2, 2, 10, 3, 'Bueno', NULL),
    (4, 'Balanza analitica digital', 6, 2, 2, 1, 'Bueno', 'Calibracion semestral'),
    (5, 'Cloruro de sodio RA (frasco 500 g)', 7, 3, 4, 2, 'Bueno', 'Reactivo de prueba'),
    (6, 'Solucion indicadora fenolftaleina', 7, 3, 2, 1, 'Bueno', 'Proxima caducidad de ejemplo');

INSERT INTO equipos (id_articulo, numero_inventario, ultimo_mantenimiento) VALUES
    (4, 'EQ-LAB-001', '2026-01-10');

INSERT INTO reactivos (id_articulo, fecha_caducidad, rombo_salud, rombo_inflamabilidad, rombo_reactividad) VALUES
    (5, DATE_ADD(CURDATE(), INTERVAL 180 DAY), 1, 0, 0),
    (6, DATE_ADD(CURDATE(), INTERVAL 15 DAY), 2, 2, 0);

INSERT INTO practicas (id_practica, id_grupo, tipo, fecha_programada, hora_inicio, hora_fin, tema, estado, observaciones) VALUES
    (1, 1, 'Ordinaria', DATE_ADD(CURDATE(), INTERVAL 2 DAY), '08:00:00', '10:00:00', 'Medicion de volumen y densidad', 'Programada', 'Practica de ejemplo'),
    (2, 2, 'Ordinaria', DATE_ADD(CURDATE(), INTERVAL 4 DAY), '10:00:00', '12:00:00', 'Preparacion de disoluciones', 'Programada', NULL);

INSERT INTO practica_mesas (id_practica, id_mesa) VALUES
    (1, 1),
    (1, 2),
    (2, 1);

INSERT INTO practica_insumos (id_practica, id_articulo, cantidad_requerida) VALUES
    (1, 1, 6),
    (1, 2, 6),
    (2, 5, 1);

INSERT INTO prestamos (id_prestamo, id_solicitante, id_responsable, id_practica, fecha_limite, estado, observaciones) VALUES
    (1, 4, 1, 1, DATE_ADD(NOW(), INTERVAL 2 HOUR), 'Abierto', 'Prestamo de demostracion');

INSERT INTO detalle_prestamo (id_prestamo, id_articulo, cantidad_prestada, cantidad_devuelta, cantidad_merma) VALUES
    (1, 1, 2, 0, 0);

INSERT INTO movimientos_inventario (id_articulo, id_usuario, id_practica, id_prestamo, tipo, cantidad, observacion) VALUES
    (1, 1, NULL, NULL, 'Entrada', 4, 'Ingreso de ejemplo al inventario'),
    (1, 1, 1, 1, 'Salida', 2, 'Salida por prestamo de ejemplo');

INSERT INTO incidencias (id_practica, id_prestamo, id_articulo, id_usuario_reporta, id_usuario_responsable, tipo, descripcion, cantidad_afectada, estado) VALUES
    (NULL, NULL, 4, 2, 1, 'Material', 'Revision preventiva de calibracion programada para el equipo.', NULL, 'Abierta');

INSERT INTO residentes_control (id_residente, id_usuario, nombre, meta_horas, actividad) VALUES
    (1, 3, 'Residente Demo', 500, 'Apoyo en control de inventario y practicas');

INSERT INTO registro_horas (id_residente, fecha, horas, actividad) VALUES
    (1, DATE_SUB(CURDATE(), INTERVAL 2 DAY), 4, 'Revision de inventario y orden de mesas'),
    (1, DATE_SUB(CURDATE(), INTERVAL 1 DAY), 4, 'Preparacion de reactivos de ejemplo');

INSERT INTO bitacora_uso_equipos (id_articulo, id_usuario, id_practica, fecha_inicio, fecha_fin, observaciones) VALUES
    (4, 2, 1, DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 46 HOUR), 'Uso de ejemplo en sesion de laboratorio');
