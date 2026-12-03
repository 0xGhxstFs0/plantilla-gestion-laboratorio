-- =====================================================================
-- SIG-LCQ: Sistema Integral de Gestion de Laboratorio de Quimica
-- Estructura completa de la base de datos: tablas, indices, vistas,
-- triggers y procedimientos almacenados.
-- Requiere MySQL 8.0.16 o superior (soporte de restricciones CHECK).
--
-- ATENCION: este script elimina y vuelve a crear la base sig_lcq.
-- =====================================================================

DROP DATABASE IF EXISTS sig_lcq;
CREATE DATABASE sig_lcq CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE sig_lcq;

-- ---------------------------------------------------------------------
-- Catalogo academico
-- ---------------------------------------------------------------------
CREATE TABLE periodos (
    id_periodo   INT AUTO_INCREMENT PRIMARY KEY,
    nombre       VARCHAR(40) NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin    DATE NOT NULL,
    UNIQUE KEY uq_periodo_nombre (nombre),
    CONSTRAINT ck_periodo_fechas CHECK (fecha_fin > fecha_inicio)
) ENGINE=InnoDB;

CREATE TABLE carreras (
    id_carrera INT AUTO_INCREMENT PRIMARY KEY,
    nombre     VARCHAR(60) NOT NULL,
    UNIQUE KEY uq_carrera_nombre (nombre)
) ENGINE=InnoDB;

-- Familia de materias: agrupa las asignaturas que siguen el mismo programa de practicas
CREATE TABLE familias_practica (
    id_familia VARCHAR(12) PRIMARY KEY,
    nombre     VARCHAR(60) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE asignaturas (
    id_asignatura INT AUTO_INCREMENT PRIMARY KEY,
    clave         VARCHAR(20) NOT NULL,
    nombre        VARCHAR(60) NOT NULL,
    id_familia    VARCHAR(12) NOT NULL,
    UNIQUE KEY uq_asignatura_clave (clave),
    FOREIGN KEY (id_familia) REFERENCES familias_practica(id_familia)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Usuarios y docentes
-- password_hash guarda "algoritmo$iteraciones$sal$hash", nunca la contrasena en claro.
-- ---------------------------------------------------------------------
CREATE TABLE usuarios (
    id_usuario            INT AUTO_INCREMENT PRIMARY KEY,
    nombre                VARCHAR(100) NOT NULL,
    usuario               VARCHAR(40)  NOT NULL,
    password_hash         VARCHAR(255) NOT NULL,
    rol                   ENUM('Responsable', 'Docente', 'Alumno', 'Residente') NOT NULL,
    debe_cambiar_password TINYINT NOT NULL DEFAULT 1,
    activo                TINYINT NOT NULL DEFAULT 1,
    UNIQUE KEY uq_usuario (usuario)
) ENGINE=InnoDB;

-- Especializacion de usuarios: quienes imparten clase tienen ademas un titulo
CREATE TABLE docentes (
    id_usuario INT PRIMARY KEY,
    titulo     VARCHAR(10) NOT NULL,
    FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Grupo = una asignatura, de una carrera, con un docente, en un periodo
CREATE TABLE grupos (
    id_grupo      INT AUTO_INCREMENT PRIMARY KEY,
    id_periodo    INT NOT NULL,
    id_asignatura INT NOT NULL,
    id_carrera    INT NOT NULL,
    id_docente    INT NOT NULL,
    letra         VARCHAR(2) NULL,
    FOREIGN KEY (id_periodo)    REFERENCES periodos(id_periodo),
    FOREIGN KEY (id_asignatura) REFERENCES asignaturas(id_asignatura),
    FOREIGN KEY (id_carrera)    REFERENCES carreras(id_carrera),
    FOREIGN KEY (id_docente)    REFERENCES docentes(id_usuario)
) ENGINE=InnoDB;

CREATE TABLE horario_clases (
    id_horario  INT AUTO_INCREMENT PRIMARY KEY,
    id_grupo    INT NOT NULL,
    dia         ENUM('Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes') NOT NULL,
    hora_inicio TIME NOT NULL,
    hora_fin    TIME NOT NULL,
    UNIQUE KEY uq_horario (id_grupo, dia, hora_inicio),
    CONSTRAINT ck_horario_horas CHECK (hora_fin > hora_inicio),
    FOREIGN KEY (id_grupo) REFERENCES grupos(id_grupo) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Programa semanal de practicas. La fecha y el tipo dependen de la semana, no del tema.
CREATE TABLE semanas (
    id_semana    INT AUTO_INCREMENT PRIMARY KEY,
    id_periodo   INT NOT NULL,
    numero       TINYINT NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin    DATE NOT NULL,
    tipo         ENUM('Normal', 'Suspensión', 'Recuperación', 'Cierre') NOT NULL DEFAULT 'Normal',
    UNIQUE KEY uq_semana (id_periodo, numero),
    CONSTRAINT ck_semana_fechas CHECK (fecha_fin >= fecha_inicio),
    FOREIGN KEY (id_periodo) REFERENCES periodos(id_periodo)
) ENGINE=InnoDB;

-- id_familia NULL significa que el tema aplica a todas las familias
CREATE TABLE programa_temas (
    id_programa INT AUTO_INCREMENT PRIMARY KEY,
    id_semana   INT NOT NULL,
    id_familia  VARCHAR(12) NULL,
    tema        VARCHAR(120) NOT NULL,
    FOREIGN KEY (id_semana)  REFERENCES semanas(id_semana) ON DELETE CASCADE,
    FOREIGN KEY (id_familia) REFERENCES familias_practica(id_familia)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Inventario: articulo (supertipo) con especializaciones Reactivo y Equipo
-- ---------------------------------------------------------------------
CREATE TABLE ubicaciones (
    id_ubicacion INT AUTO_INCREMENT PRIMARY KEY,
    nombre       VARCHAR(60) NOT NULL,
    UNIQUE KEY uq_ubicacion_nombre (nombre)
) ENGINE=InnoDB;

CREATE TABLE categorias (
    id_categoria INT AUTO_INCREMENT PRIMARY KEY,
    nombre       VARCHAR(40) NOT NULL,
    tipo         ENUM('Material', 'Reactivo', 'Equipo') NOT NULL,
    UNIQUE KEY uq_categoria_nombre (nombre)
) ENGINE=InnoDB;

CREATE TABLE articulos (
    id_articulo   INT AUTO_INCREMENT PRIMARY KEY,
    nombre        VARCHAR(120) NOT NULL,
    id_categoria  INT NOT NULL,
    id_ubicacion  INT NULL,
    cantidad      INT NOT NULL DEFAULT 0,
    stock_minimo  INT NOT NULL DEFAULT 0,
    estado        ENUM('Bueno', 'Regular', 'Dañado', 'Caducado', 'Agotado') NOT NULL DEFAULT 'Bueno',
    observaciones VARCHAR(255) NULL,
    UNIQUE KEY uq_articulo (nombre, id_categoria),
    CONSTRAINT ck_articulo_cantidad CHECK (cantidad >= 0),
    CONSTRAINT ck_articulo_stock_minimo CHECK (stock_minimo >= 0),
    FOREIGN KEY (id_categoria) REFERENCES categorias(id_categoria),
    FOREIGN KEY (id_ubicacion) REFERENCES ubicaciones(id_ubicacion) ON DELETE SET NULL
) ENGINE=InnoDB;

-- Atributos especificos de reactivos (rombo de seguridad NFPA: 0 a 4)
CREATE TABLE reactivos (
    id_articulo          INT PRIMARY KEY,
    fecha_caducidad      DATE NULL,
    rombo_salud          TINYINT NULL,
    rombo_inflamabilidad TINYINT NULL,
    rombo_reactividad    TINYINT NULL,
    CONSTRAINT ck_rombo CHECK (
        (rombo_salud IS NULL OR rombo_salud BETWEEN 0 AND 4) AND
        (rombo_inflamabilidad IS NULL OR rombo_inflamabilidad BETWEEN 0 AND 4) AND
        (rombo_reactividad IS NULL OR rombo_reactividad BETWEEN 0 AND 4)),
    FOREIGN KEY (id_articulo) REFERENCES articulos(id_articulo) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Atributos especificos de equipos (activo fijo)
CREATE TABLE equipos (
    id_articulo          INT PRIMARY KEY,
    numero_inventario    VARCHAR(40) NULL,
    ultimo_mantenimiento DATE NULL,
    UNIQUE KEY uq_equipo_inventario (numero_inventario),
    FOREIGN KEY (id_articulo) REFERENCES articulos(id_articulo) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Practicas y mesas de trabajo
-- ---------------------------------------------------------------------
CREATE TABLE mesas_trabajo (
    id_mesa     INT AUTO_INCREMENT PRIMARY KEY,
    numero      TINYINT NOT NULL,
    descripcion VARCHAR(120) NOT NULL,
    largo_m     DECIMAL(4,2) NULL,
    ancho_m     DECIMAL(4,2) NULL,
    UNIQUE KEY uq_mesa_numero (numero)
) ENGINE=InnoDB;

-- El docente y la materia provienen del grupo
CREATE TABLE practicas (
    id_practica      INT AUTO_INCREMENT PRIMARY KEY,
    id_grupo         INT NOT NULL,
    tipo             ENUM('Ordinaria', 'Recuperación') NOT NULL DEFAULT 'Ordinaria',
    fecha_programada DATE NOT NULL,
    hora_inicio      TIME NOT NULL,
    hora_fin         TIME NOT NULL,
    tema             VARCHAR(120) NULL,
    estado           ENUM('Programada', 'Realizada', 'Suspendida') NOT NULL DEFAULT 'Programada',
    observaciones    VARCHAR(255) NULL,
    CONSTRAINT ck_practicas_horas CHECK (hora_fin > hora_inicio),
    FOREIGN KEY (id_grupo) REFERENCES grupos(id_grupo)
) ENGINE=InnoDB;

CREATE TABLE practica_mesas (
    id_practica INT NOT NULL,
    id_mesa     INT NOT NULL,
    PRIMARY KEY (id_practica, id_mesa),
    FOREIGN KEY (id_practica) REFERENCES practicas(id_practica) ON DELETE CASCADE,
    FOREIGN KEY (id_mesa)     REFERENCES mesas_trabajo(id_mesa)
) ENGINE=InnoDB;

CREATE TABLE practica_insumos (
    id_practica        INT NOT NULL,
    id_articulo        INT NOT NULL,
    cantidad_requerida INT NOT NULL,
    PRIMARY KEY (id_practica, id_articulo),
    CONSTRAINT ck_insumos_cantidad CHECK (cantidad_requerida > 0),
    FOREIGN KEY (id_practica) REFERENCES practicas(id_practica) ON DELETE CASCADE,
    FOREIGN KEY (id_articulo) REFERENCES articulos(id_articulo)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Prestamos y devoluciones
-- ---------------------------------------------------------------------
CREATE TABLE prestamos (
    id_prestamo    INT AUTO_INCREMENT PRIMARY KEY,
    id_solicitante INT NOT NULL,
    id_responsable INT NOT NULL,
    id_practica    INT NULL,
    fecha_prestamo DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_limite   DATETIME NULL,
    estado         ENUM('Abierto', 'Devuelto', 'Con adeudo') NOT NULL DEFAULT 'Abierto',
    observaciones  VARCHAR(255) NULL,
    FOREIGN KEY (id_solicitante) REFERENCES usuarios(id_usuario),
    FOREIGN KEY (id_responsable) REFERENCES usuarios(id_usuario),
    FOREIGN KEY (id_practica)    REFERENCES practicas(id_practica) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE detalle_prestamo (
    id_prestamo       INT NOT NULL,
    id_articulo       INT NOT NULL,
    cantidad_prestada INT NOT NULL,
    cantidad_devuelta INT NOT NULL DEFAULT 0,
    cantidad_merma    INT NOT NULL DEFAULT 0,
    PRIMARY KEY (id_prestamo, id_articulo),
    CONSTRAINT ck_detalle_prestada CHECK (cantidad_prestada > 0),
    CONSTRAINT ck_detalle_devuelta CHECK (cantidad_devuelta >= 0 AND cantidad_merma >= 0),
    CONSTRAINT ck_detalle_total CHECK (cantidad_devuelta + cantidad_merma <= cantidad_prestada),
    FOREIGN KEY (id_prestamo) REFERENCES prestamos(id_prestamo) ON DELETE CASCADE,
    FOREIGN KEY (id_articulo) REFERENCES articulos(id_articulo)
) ENGINE=InnoDB;

-- Bitacora de movimientos del inventario. Un trigger ajusta la existencia con cada registro.
CREATE TABLE movimientos_inventario (
    id_movimiento INT AUTO_INCREMENT PRIMARY KEY,
    id_articulo   INT NOT NULL,
    id_usuario    INT NOT NULL,
    id_practica   INT NULL,
    id_prestamo   INT NULL,
    tipo          ENUM('Entrada', 'Salida', 'Devolución') NOT NULL,
    cantidad      INT NOT NULL,
    observacion   VARCHAR(200) NULL,
    fecha         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_movimiento_cantidad CHECK (cantidad > 0),
    FOREIGN KEY (id_articulo) REFERENCES articulos(id_articulo),
    FOREIGN KEY (id_usuario)  REFERENCES usuarios(id_usuario),
    FOREIGN KEY (id_practica) REFERENCES practicas(id_practica) ON DELETE SET NULL,
    FOREIGN KEY (id_prestamo) REFERENCES prestamos(id_prestamo) ON DELETE SET NULL
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Incidencias, residentes y bitacoras
-- ---------------------------------------------------------------------
CREATE TABLE incidencias (
    id_incidencia          INT AUTO_INCREMENT PRIMARY KEY,
    id_practica            INT NULL,
    id_prestamo            INT NULL,
    id_articulo            INT NULL,
    id_usuario_reporta     INT NULL,
    id_usuario_responsable INT NULL,
    tipo                   ENUM('Infraestructura', 'Material', 'Servicios', 'Seguridad', 'Otro') NOT NULL DEFAULT 'Otro',
    descripcion            TEXT NOT NULL,
    cantidad_afectada      INT NULL,
    estado                 ENUM('Abierta', 'Resuelta') NOT NULL DEFAULT 'Abierta',
    fecha_reporte          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_resolucion       DATETIME NULL,
    FOREIGN KEY (id_practica)            REFERENCES practicas(id_practica) ON DELETE SET NULL,
    FOREIGN KEY (id_prestamo)            REFERENCES prestamos(id_prestamo) ON DELETE SET NULL,
    FOREIGN KEY (id_articulo)            REFERENCES articulos(id_articulo) ON DELETE SET NULL,
    FOREIGN KEY (id_usuario_reporta)     REFERENCES usuarios(id_usuario)   ON DELETE SET NULL,
    FOREIGN KEY (id_usuario_responsable) REFERENCES usuarios(id_usuario)   ON DELETE SET NULL
) ENGINE=InnoDB;

-- Las horas acumuladas se calculan sumando registro_horas (vista v_avance_residentes)
CREATE TABLE residentes_control (
    id_residente INT AUTO_INCREMENT PRIMARY KEY,
    id_usuario   INT NULL,
    nombre       VARCHAR(100) NOT NULL,
    meta_horas   INT NOT NULL DEFAULT 500,
    actividad    VARCHAR(200) NULL,
    CONSTRAINT ck_residente_meta CHECK (meta_horas > 0),
    FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE registro_horas (
    id_registro  INT AUTO_INCREMENT PRIMARY KEY,
    id_residente INT NOT NULL,
    fecha        DATE NOT NULL,
    horas        INT NOT NULL,
    actividad    VARCHAR(200) NULL,
    CONSTRAINT ck_registro_horas CHECK (horas > 0),
    FOREIGN KEY (id_residente) REFERENCES residentes_control(id_residente) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Bitacora de uso de equipos
CREATE TABLE bitacora_uso_equipos (
    id_uso        INT AUTO_INCREMENT PRIMARY KEY,
    id_articulo   INT NOT NULL,
    id_usuario    INT NOT NULL,
    id_practica   INT NULL,
    fecha_inicio  DATETIME NOT NULL,
    fecha_fin     DATETIME NULL,
    observaciones VARCHAR(255) NULL,
    CONSTRAINT ck_uso_fechas CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio),
    FOREIGN KEY (id_articulo) REFERENCES equipos(id_articulo),
    FOREIGN KEY (id_usuario)  REFERENCES usuarios(id_usuario),
    FOREIGN KEY (id_practica) REFERENCES practicas(id_practica) ON DELETE SET NULL
) ENGINE=InnoDB;

-- Auditoria de cambios y eliminaciones sobre articulos
CREATE TABLE auditoria (
    id_auditoria   INT AUTO_INCREMENT PRIMARY KEY,
    tabla          VARCHAR(40) NOT NULL,
    id_registro    INT NOT NULL,
    accion         ENUM('UPDATE', 'DELETE') NOT NULL,
    detalle        VARCHAR(500) NULL,
    usuario_bd     VARCHAR(80) NOT NULL,
    id_usuario_app INT NULL,
    fecha          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- INDICES
-- ---------------------------------------------------------------------
CREATE INDEX idx_articulos_nombre       ON articulos (nombre);
CREATE INDEX idx_articulos_estado       ON articulos (estado);
CREATE INDEX idx_reactivos_caducidad    ON reactivos (fecha_caducidad);
CREATE INDEX idx_mov_fecha              ON movimientos_inventario (fecha);
CREATE INDEX idx_mov_articulo_fecha     ON movimientos_inventario (id_articulo, fecha);
CREATE INDEX idx_practicas_fecha_hora   ON practicas (fecha_programada, hora_inicio, hora_fin);
CREATE INDEX idx_horario_dia_hora       ON horario_clases (dia, hora_inicio);
CREATE INDEX idx_prestamos_estado       ON prestamos (estado, fecha_prestamo);
CREATE INDEX idx_incidencias_estado     ON incidencias (estado, fecha_reporte);
CREATE INDEX idx_uso_equipo_fecha       ON bitacora_uso_equipos (id_articulo, fecha_inicio);
CREATE INDEX idx_auditoria_registro     ON auditoria (tabla, id_registro);
CREATE INDEX idx_auditoria_fecha        ON auditoria (fecha);

-- ---------------------------------------------------------------------
-- VISTAS
-- ---------------------------------------------------------------------
CREATE VIEW v_inventario_alertas AS
SELECT a.id_articulo,
       a.nombre,
       c.nombre AS categoria,
       u.nombre AS ubicacion,
       a.cantidad,
       a.stock_minimo,
       a.estado,
       r.fecha_caducidad,
       DATEDIFF(r.fecha_caducidad, CURDATE()) AS dias_para_caducar,
       CASE
           WHEN a.estado = 'Caducado' OR r.fecha_caducidad < CURDATE() THEN 'Caducado'
           WHEN a.estado = 'Dañado' THEN 'Dañado'
           WHEN a.cantidad = 0 THEN 'Agotado'
           WHEN a.stock_minimo > 0 AND a.cantidad <= a.stock_minimo THEN 'Bajo stock mínimo'
           ELSE 'Por caducar (30 días)'
       END AS alerta
FROM articulos a
JOIN categorias c        ON c.id_categoria = a.id_categoria
LEFT JOIN ubicaciones u  ON u.id_ubicacion = a.id_ubicacion
LEFT JOIN reactivos r    ON r.id_articulo = a.id_articulo
WHERE a.estado IN ('Caducado', 'Dañado', 'Agotado')
   OR a.cantidad = 0
   OR (a.stock_minimo > 0 AND a.cantidad <= a.stock_minimo)
   OR r.fecha_caducidad <= DATE_ADD(CURDATE(), INTERVAL 30 DAY);

CREATE VIEW v_prestamos_pendientes AS
SELECT p.id_prestamo,
       p.fecha_prestamo,
       p.fecha_limite,
       s.nombre AS solicitante,
       s.rol    AS rol_solicitante,
       a.nombre AS articulo,
       d.cantidad_prestada,
       d.cantidad_devuelta,
       d.cantidad_merma,
       (d.cantidad_prestada - d.cantidad_devuelta - d.cantidad_merma) AS por_devolver,
       p.estado,
       CASE
           WHEN i.id_incidencia IS NOT NULL THEN 'Adeudo por merma'
           WHEN p.fecha_limite IS NOT NULL AND p.fecha_limite < NOW() THEN 'Vencido'
           ELSE 'En curso'
       END AS situacion
FROM prestamos p
JOIN detalle_prestamo d ON d.id_prestamo = p.id_prestamo
JOIN usuarios s         ON s.id_usuario = p.id_solicitante
JOIN articulos a        ON a.id_articulo = d.id_articulo
LEFT JOIN incidencias i ON i.id_prestamo = p.id_prestamo
                       AND i.id_articulo = d.id_articulo
                       AND i.estado = 'Abierta'
WHERE (d.cantidad_prestada - d.cantidad_devuelta - d.cantidad_merma) > 0
   OR i.id_incidencia IS NOT NULL;

CREATE VIEW v_consumo_reactivos AS
SELECT a.id_articulo,
       a.nombre AS reactivo,
       YEAR(m.fecha)  AS anio,
       MONTH(m.fecha) AS mes,
       SUM(CASE WHEN m.tipo = 'Salida'     THEN m.cantidad ELSE 0 END) AS salidas,
       SUM(CASE WHEN m.tipo = 'Devolución' THEN m.cantidad ELSE 0 END) AS devoluciones,
       SUM(CASE WHEN m.tipo = 'Salida'     THEN m.cantidad
                WHEN m.tipo = 'Devolución' THEN -m.cantidad ELSE 0 END) AS consumo_neto
FROM movimientos_inventario m
JOIN articulos a ON a.id_articulo = m.id_articulo
JOIN reactivos r ON r.id_articulo = a.id_articulo
WHERE m.tipo IN ('Salida', 'Devolución')
GROUP BY a.id_articulo, a.nombre, YEAR(m.fecha), MONTH(m.fecha);

CREATE VIEW v_horario_semanal AS
SELECT h.id_horario,
       h.dia,
       TIME_FORMAT(h.hora_inicio, '%H:%i') AS hora_inicio,
       TIME_FORMAT(h.hora_fin, '%H:%i')    AS hora_fin,
       CONCAT(s.clave, '-', COALESCE(g.letra, '?')) AS grupo,
       s.nombre AS materia,
       c.nombre AS carrera,
       CONCAT(d.titulo, ' ', u.nombre) AS docente,
       p.nombre AS periodo
FROM horario_clases h
JOIN grupos g       ON g.id_grupo = h.id_grupo
JOIN asignaturas s  ON s.id_asignatura = g.id_asignatura
JOIN carreras c     ON c.id_carrera = g.id_carrera
JOIN docentes d     ON d.id_usuario = g.id_docente
JOIN usuarios u     ON u.id_usuario = d.id_usuario
JOIN periodos p     ON p.id_periodo = g.id_periodo
ORDER BY FIELD(h.dia, 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes'), h.hora_inicio;

CREATE VIEW v_avance_residentes AS
SELECT r.id_residente,
       r.nombre,
       COALESCE(SUM(h.horas), 0) AS horas_acumuladas,
       r.meta_horas,
       ROUND(100 * COALESCE(SUM(h.horas), 0) / r.meta_horas, 1) AS porcentaje
FROM residentes_control r
LEFT JOIN registro_horas h ON h.id_residente = r.id_residente
GROUP BY r.id_residente, r.nombre, r.meta_horas;

-- ---------------------------------------------------------------------
-- TRIGGERS
-- ---------------------------------------------------------------------
DELIMITER $$

CREATE TRIGGER trg_mov_valida_salida
BEFORE INSERT ON movimientos_inventario
FOR EACH ROW
BEGIN
    DECLARE v_existencia INT;
    IF NEW.tipo = 'Salida' THEN
        SELECT cantidad INTO v_existencia FROM articulos WHERE id_articulo = NEW.id_articulo;
        IF v_existencia < NEW.cantidad THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Existencias insuficientes para registrar la salida';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_mov_actualiza_inventario
AFTER INSERT ON movimientos_inventario
FOR EACH ROW
BEGIN
    DECLARE v_nueva INT;
    SELECT CASE WHEN NEW.tipo = 'Salida' THEN cantidad - NEW.cantidad ELSE cantidad + NEW.cantidad END
      INTO v_nueva
      FROM articulos WHERE id_articulo = NEW.id_articulo;
    UPDATE articulos
       SET cantidad = v_nueva,
           estado = CASE
                       WHEN v_nueva = 0 AND estado IN ('Bueno', 'Regular') THEN 'Agotado'
                       WHEN v_nueva > 0 AND estado = 'Agotado' THEN 'Bueno'
                       ELSE estado
                    END
     WHERE id_articulo = NEW.id_articulo;
END$$

CREATE TRIGGER trg_mesa_disponible
BEFORE INSERT ON practica_mesas
FOR EACH ROW
BEGIN
    DECLARE v_fecha DATE;
    DECLARE v_inicio TIME;
    DECLARE v_fin TIME;
    DECLARE v_ocupada INT;
    SELECT fecha_programada, hora_inicio, hora_fin INTO v_fecha, v_inicio, v_fin
      FROM practicas WHERE id_practica = NEW.id_practica;
    SELECT COUNT(*) INTO v_ocupada
      FROM practica_mesas pm
      JOIN practicas p ON p.id_practica = pm.id_practica
     WHERE pm.id_mesa = NEW.id_mesa
       AND pm.id_practica <> NEW.id_practica
       AND p.estado <> 'Suspendida'
       AND p.fecha_programada = v_fecha
       AND p.hora_inicio < v_fin
       AND p.hora_fin > v_inicio;
    IF v_ocupada > 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La mesa de trabajo ya está ocupada en ese horario';
    END IF;
END$$

CREATE TRIGGER trg_auditoria_articulos_update
AFTER UPDATE ON articulos
FOR EACH ROW
BEGIN
    IF NOT (OLD.nombre <=> NEW.nombre AND OLD.estado <=> NEW.estado
            AND OLD.stock_minimo <=> NEW.stock_minimo AND OLD.id_ubicacion <=> NEW.id_ubicacion
            AND OLD.id_categoria <=> NEW.id_categoria AND OLD.observaciones <=> NEW.observaciones) THEN
        INSERT INTO auditoria (tabla, id_registro, accion, detalle, usuario_bd, id_usuario_app)
        VALUES ('articulos', NEW.id_articulo, 'UPDATE',
                CONCAT_WS('; ',
                    IF(OLD.nombre <=> NEW.nombre, NULL, CONCAT('nombre: ', OLD.nombre, ' -> ', NEW.nombre)),
                    IF(OLD.estado <=> NEW.estado, NULL, CONCAT('estado: ', OLD.estado, ' -> ', NEW.estado)),
                    IF(OLD.stock_minimo <=> NEW.stock_minimo, NULL, CONCAT('stock mínimo: ', OLD.stock_minimo, ' -> ', NEW.stock_minimo)),
                    IF(OLD.id_ubicacion <=> NEW.id_ubicacion, NULL, 'ubicación modificada'),
                    IF(OLD.id_categoria <=> NEW.id_categoria, NULL, 'categoría modificada'),
                    IF(OLD.observaciones <=> NEW.observaciones, NULL, 'observaciones modificadas')),
                CURRENT_USER(), @usuario_app);
    END IF;
END$$

CREATE TRIGGER trg_auditoria_articulos_delete
AFTER DELETE ON articulos
FOR EACH ROW
BEGIN
    INSERT INTO auditoria (tabla, id_registro, accion, detalle, usuario_bd, id_usuario_app)
    VALUES ('articulos', OLD.id_articulo, 'DELETE', CONCAT('eliminado: ', OLD.nombre), CURRENT_USER(), @usuario_app);
END$$

-- ---------------------------------------------------------------------
-- PROCEDIMIENTOS ALMACENADOS
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_registrar_prestamo(
    IN    p_id_solicitante INT,
    IN    p_id_responsable INT,
    IN    p_id_practica    INT,
    IN    p_id_articulo    INT,
    IN    p_cantidad       INT,
    IN    p_fecha_limite   DATETIME,
    INOUT p_id_prestamo    INT)
BEGIN
    DECLARE v_rol_solicitante VARCHAR(20) DEFAULT NULL;
    DECLARE v_rol_responsable VARCHAR(20) DEFAULT NULL;
    DECLARE v_existencia INT DEFAULT NULL;
    DECLARE v_estado_articulo VARCHAR(20) DEFAULT NULL;
    DECLARE v_estado_prestamo VARCHAR(20) DEFAULT NULL;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    IF p_cantidad IS NULL OR p_cantidad <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La cantidad prestada debe ser mayor a cero';
    END IF;

    START TRANSACTION;

    SELECT rol INTO v_rol_solicitante FROM usuarios WHERE id_usuario = p_id_solicitante AND activo = 1;
    IF v_rol_solicitante IS NULL OR v_rol_solicitante NOT IN ('Alumno', 'Docente', 'Residente') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El solicitante debe ser un alumno, docente o residente activo';
    END IF;

    SELECT rol INTO v_rol_responsable FROM usuarios WHERE id_usuario = p_id_responsable AND activo = 1;
    IF v_rol_responsable IS NULL OR v_rol_responsable NOT IN ('Responsable', 'Residente') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Quien entrega el material debe ser el responsable o un residente activo';
    END IF;

    SELECT cantidad, estado INTO v_existencia, v_estado_articulo
      FROM articulos WHERE id_articulo = p_id_articulo FOR UPDATE;
    IF v_existencia IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El artículo no existe';
    END IF;
    IF v_estado_articulo IN ('Dañado', 'Caducado') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El artículo está dañado o caducado y no se puede prestar';
    END IF;
    IF v_existencia < p_cantidad THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Existencias insuficientes para el préstamo';
    END IF;

    IF p_id_prestamo IS NULL THEN
        INSERT INTO prestamos (id_solicitante, id_responsable, id_practica, fecha_limite)
        VALUES (p_id_solicitante, p_id_responsable, p_id_practica, p_fecha_limite);
        SET p_id_prestamo = LAST_INSERT_ID();
    ELSE
        SELECT estado INTO v_estado_prestamo FROM prestamos WHERE id_prestamo = p_id_prestamo FOR UPDATE;
        IF v_estado_prestamo IS NULL OR v_estado_prestamo <> 'Abierto' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El préstamo no existe o ya no está abierto';
        END IF;
    END IF;

    INSERT INTO detalle_prestamo (id_prestamo, id_articulo, cantidad_prestada)
    VALUES (p_id_prestamo, p_id_articulo, p_cantidad)
    ON DUPLICATE KEY UPDATE cantidad_prestada = cantidad_prestada + p_cantidad;

    INSERT INTO movimientos_inventario (id_articulo, id_usuario, id_practica, id_prestamo, tipo, cantidad, observacion)
    VALUES (p_id_articulo, p_id_responsable, p_id_practica, p_id_prestamo, 'Salida', p_cantidad, 'Préstamo de material');

    COMMIT;
END$$

CREATE PROCEDURE sp_registrar_devolucion(
    IN p_id_prestamo INT,
    IN p_id_articulo INT,
    IN p_devueltas   INT,
    IN p_merma       INT,
    IN p_id_usuario  INT)
BEGIN
    DECLARE v_prestada INT DEFAULT NULL;
    DECLARE v_devuelta INT DEFAULT 0;
    DECLARE v_merma_previa INT DEFAULT 0;
    DECLARE v_solicitante INT DEFAULT NULL;
    DECLARE v_practica INT DEFAULT NULL;
    DECLARE v_articulo VARCHAR(120) DEFAULT NULL;
    DECLARE v_pendiente INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    SET p_devueltas = COALESCE(p_devueltas, 0);
    SET p_merma = COALESCE(p_merma, 0);
    IF p_devueltas < 0 OR p_merma < 0 OR p_devueltas + p_merma = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Indica la cantidad devuelta o la cantidad de merma';
    END IF;

    START TRANSACTION;

    SELECT d.cantidad_prestada, d.cantidad_devuelta, d.cantidad_merma, p.id_solicitante, p.id_practica, a.nombre
      INTO v_prestada, v_devuelta, v_merma_previa, v_solicitante, v_practica, v_articulo
      FROM detalle_prestamo d
      JOIN prestamos p  ON p.id_prestamo = d.id_prestamo
      JOIN articulos a  ON a.id_articulo = d.id_articulo
     WHERE d.id_prestamo = p_id_prestamo AND d.id_articulo = p_id_articulo
       FOR UPDATE;
    IF v_prestada IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ese artículo no forma parte del préstamo';
    END IF;

    SET v_pendiente = v_prestada - v_devuelta - v_merma_previa;
    IF p_devueltas + p_merma > v_pendiente THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Se intenta devolver más de lo que está pendiente';
    END IF;

    UPDATE detalle_prestamo
       SET cantidad_devuelta = cantidad_devuelta + p_devueltas,
           cantidad_merma = cantidad_merma + p_merma
     WHERE id_prestamo = p_id_prestamo AND id_articulo = p_id_articulo;

    IF p_devueltas > 0 THEN
        INSERT INTO movimientos_inventario (id_articulo, id_usuario, id_practica, id_prestamo, tipo, cantidad, observacion)
        VALUES (p_id_articulo, p_id_usuario, v_practica, p_id_prestamo, 'Devolución', p_devueltas, 'Devolución de préstamo');
    END IF;

    IF p_merma > 0 THEN
        INSERT INTO incidencias (id_practica, id_prestamo, id_articulo, id_usuario_reporta, id_usuario_responsable,
                                 tipo, descripcion, cantidad_afectada)
        VALUES (v_practica, p_id_prestamo, p_id_articulo, p_id_usuario, v_solicitante, 'Material',
                CONCAT('Merma en el préstamo #', p_id_prestamo, ': ', p_merma, ' pieza(s) de ', v_articulo), p_merma);
    END IF;

    UPDATE prestamos
       SET estado = CASE
              WHEN EXISTS (SELECT 1 FROM detalle_prestamo
                            WHERE id_prestamo = p_id_prestamo
                              AND cantidad_prestada > cantidad_devuelta + cantidad_merma) THEN 'Abierto'
              WHEN EXISTS (SELECT 1 FROM detalle_prestamo
                            WHERE id_prestamo = p_id_prestamo AND cantidad_merma > 0) THEN 'Con adeudo'
              ELSE 'Devuelto'
           END
     WHERE id_prestamo = p_id_prestamo;

    COMMIT;
END$$

CREATE PROCEDURE sp_reporte_caducidades(IN p_dias INT)
BEGIN
    SELECT a.id_articulo,
           a.nombre AS reactivo,
           a.cantidad,
           u.nombre AS ubicacion,
           r.fecha_caducidad,
           DATEDIFF(r.fecha_caducidad, CURDATE()) AS dias_restantes,
           CASE WHEN r.fecha_caducidad < CURDATE() THEN 'Caducado' ELSE 'Por caducar' END AS situacion
      FROM reactivos r
      JOIN articulos a        ON a.id_articulo = r.id_articulo
      LEFT JOIN ubicaciones u ON u.id_ubicacion = a.id_ubicacion
     WHERE r.fecha_caducidad IS NOT NULL
       AND r.fecha_caducidad <= DATE_ADD(CURDATE(), INTERVAL COALESCE(p_dias, 30) DAY)
     ORDER BY r.fecha_caducidad;
END$$

CREATE PROCEDURE sp_reporte_consumo_reactivos(IN p_desde DATE, IN p_hasta DATE)
BEGIN
    SELECT a.nombre AS reactivo,
           SUM(CASE WHEN m.tipo = 'Salida' THEN m.cantidad ELSE 0 END)     AS salidas,
           SUM(CASE WHEN m.tipo = 'Devolución' THEN m.cantidad ELSE 0 END) AS devoluciones,
           SUM(CASE WHEN m.tipo = 'Salida' THEN m.cantidad
                    WHEN m.tipo = 'Devolución' THEN -m.cantidad ELSE 0 END) AS consumo_neto
      FROM movimientos_inventario m
      JOIN articulos a ON a.id_articulo = m.id_articulo
      JOIN reactivos r ON r.id_articulo = a.id_articulo
     WHERE m.tipo IN ('Salida', 'Devolución')
       AND DATE(m.fecha) BETWEEN p_desde AND p_hasta
     GROUP BY a.id_articulo, a.nombre
     ORDER BY consumo_neto DESC;
END$$

DELIMITER ;
