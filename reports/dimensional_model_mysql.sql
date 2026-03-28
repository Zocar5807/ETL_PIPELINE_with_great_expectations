-- ============================================================
-- DDL del modelo estrella para MySQL
-- proyecto: retail_dw  |  Lab 4 ETL
-- ============================================================
-- para correrlo: mysql -u <usuario> -p < dimensional_model_mysql.sql
-- o pegarlo directo en MySQL Workbench y ejecutar todo
-- ============================================================


-- ── Base de datos ────────────────────────────────────────────
CREATE DATABASE IF NOT EXISTS retail_dw
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE retail_dw;


-- ── Borrado en orden inverso (fact primero, dims después) ────
-- hay que borrar en este orden para no romper las FK constraints
DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_location;
DROP TABLE IF EXISTS dim_date;


-- ── dim_date ─────────────────────────────────────────────────
-- cubre los 365 días del 2023, no solo los que aparecen en el dataset
-- así el análisis de series de tiempo no tiene huecos
CREATE TABLE dim_date (
    date_id      INT          NOT NULL,  -- clave en formato YYYYMMDD, ej: 20230315
    full_date    DATE         NOT NULL,  -- la fecha completa para joins con datetime
    year         INT          NOT NULL,  -- siempre 2023 en nuestro caso
    month        INT          NOT NULL,  -- 1 = enero, 12 = diciembre
    month_name   VARCHAR(20)  NOT NULL,  -- "January", "February", etc.
    day_of_week  INT          NOT NULL,  -- 0 = lunes, 6 = domingo (convenio Python/pandas)
    day_name     VARCHAR(20)  NOT NULL,  -- "Monday", "Tuesday", etc.
    PRIMARY KEY (date_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- ── dim_product ──────────────────────────────────────────────
-- los 8 productos del catálogo con su id sustituto
-- Mouse, Printer, Monitor, Phone, Laptop, Headphones, Keyboard, Tablet
CREATE TABLE dim_product (
    product_id    INT          NOT NULL AUTO_INCREMENT,  -- llave sustituta generada acá
    product_name  VARCHAR(100) NOT NULL,                 -- nombre canónico del producto
    PRIMARY KEY (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- ── dim_customer ─────────────────────────────────────────────
-- los clientes únicos; customer_id también funciona como llave natural
-- no usamos AUTO_INCREMENT porque el id viene directamente del dataset
CREATE TABLE dim_customer (
    customer_id   BIGINT  NOT NULL,  -- id original del cliente (viene del csv)
    customer_key  BIGINT  NOT NULL,  -- alias de customer_id, por convención de DW
    PRIMARY KEY (customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- ── dim_location ─────────────────────────────────────────────
-- los 4 países donde operamos: Colombia, Ecuador, Peru, Chile
CREATE TABLE dim_location (
    location_id  INT         NOT NULL AUTO_INCREMENT,  -- llave sustituta
    country      VARCHAR(50) NOT NULL,                 -- nombre normalizado del país
    PRIMARY KEY (location_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- ── fact_sales ───────────────────────────────────────────────
-- tabla central del esquema estrella, una fila = una transacción
-- todas las FK apuntan a sus dimensiones correspondientes
CREATE TABLE fact_sales (
    sale_id        INT     NOT NULL AUTO_INCREMENT,  -- llave sustituta de la transacción
    invoice_id     BIGINT  NOT NULL,                 -- id original de la factura
    product_id     INT     NOT NULL,                 -- FK -> dim_product
    customer_id    BIGINT  NOT NULL,                 -- FK -> dim_customer
    location_id    INT     NOT NULL,                 -- FK -> dim_location
    date_id        INT     NOT NULL,                 -- FK -> dim_date (formato YYYYMMDD)
    quantity       INT     NOT NULL,                 -- unidades vendidas (>= 1)
    price          FLOAT   NOT NULL,                 -- precio unitario en USD
    total_revenue  FLOAT   NOT NULL,                 -- quantity * price

    PRIMARY KEY (sale_id),

    -- FK constraints explícitas, InnoDB las valida en tiempo de ejecución
    CONSTRAINT fk_fact_product
        FOREIGN KEY (product_id)   REFERENCES dim_product(product_id),
    CONSTRAINT fk_fact_customer
        FOREIGN KEY (customer_id)  REFERENCES dim_customer(customer_id),
    CONSTRAINT fk_fact_location
        FOREIGN KEY (location_id)  REFERENCES dim_location(location_id),
    CONSTRAINT fk_fact_date
        FOREIGN KEY (date_id)      REFERENCES dim_date(date_id)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- ============================================================
-- Notas del modelo
-- ============================================================
--
-- GRANULARIDAD
--   fact_sales: cada fila es una transacción individual
--   (una factura puede tener un solo producto en este dataset)
--
-- PROPÓSITO DE CADA TABLA
--
--   dim_date
--     por qué existe: para poder agrupar ventas por mes, día de semana,
--     etc. sin tener que parsear fechas en cada consulta.
--     cubre todos los 365 días del 2023 aunque no todos tengan ventas,
--     así las consultas de tendencias no tienen huecos en la serie.
--
--   dim_product
--     por qué existe: para normalizar el nombre del producto y evitar
--     que "mouse", "Mouse" y "MOUSE" cuenten como tres productos distintos.
--     permite agregar atributos extra del producto en el futuro (categoría, etc.)
--
--   dim_customer
--     por qué existe: para poder segmentar ventas por cliente y calcular
--     métricas como frecuencia de compra o valor de vida del cliente (LTV).
--
--   dim_location
--     por qué existe: para agrupar ventas por país sin repetir el string
--     "Colombia" en cada fila de fact_sales. también permite agregar
--     región, ciudad, etc. sin tocar la tabla de hechos.
--
--   fact_sales
--     por qué existe: es el corazón del modelo, guarda los hechos medibles
--     (quantity, price, total_revenue) con llaves foráneas a todas las
--     dimensiones. todas las consultas de negocio van a pasar por acá.
--
-- ============================================================
