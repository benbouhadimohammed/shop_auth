-- ShopDZ : schéma PostgreSQL. Relançable : il supprime puis recrée les tables.
DROP TABLE IF EXISTS order_items, orders, products, customers,
  auth_logs, revoked_tokens, refresh_tokens, api_keys, machine_clients, users CASCADE;

-- ===== Authentification (utilisées par Rania, Yasmine, Lydia) =====
CREATE TABLE users (
  id              SERIAL PRIMARY KEY,
  username        VARCHAR(50) NOT NULL UNIQUE,
  password_hash   TEXT NOT NULL,                 -- bcrypt
  totp_secret_enc TEXT,                          -- secret TOTP chiffré
  last_totp_step  BIGINT,                        -- empêche de réutiliser un code
  role            VARCHAR(20) NOT NULL DEFAULT 'analyst' CHECK (role IN ('analyst','admin')),
  failed_attempts INT NOT NULL DEFAULT 0,
  locked_until    TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE refresh_tokens (
  id         SERIAL PRIMARY KEY,
  user_id    INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  session_id UUID NOT NULL,                      -- pour révoquer toute la session
  token_hash CHAR(64) NOT NULL UNIQUE,           -- SHA-256
  expires_at TIMESTAMPTZ NOT NULL,
  used_at    TIMESTAMPTZ,
  revoked_at TIMESTAMPTZ
);

CREATE TABLE revoked_tokens (
  jti        UUID PRIMARY KEY,                   -- identifiant du JWT révoqué
  expires_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE api_keys (
  id          SERIAL PRIMARY KEY,
  client_name VARCHAR(100) NOT NULL,
  key_hash    CHAR(64) NOT NULL UNIQUE,          -- SHA-256
  expires_at  TIMESTAMPTZ NOT NULL,
  revoked_at  TIMESTAMPTZ,                       -- vide = clé active
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE machine_clients (                   -- client credentials (job Spark)
  client_id       VARCHAR(50) PRIMARY KEY,
  secret_hash     TEXT NOT NULL,                 -- bcrypt
  role            VARCHAR(20) NOT NULL DEFAULT 'spark_job',
  active          BOOLEAN NOT NULL DEFAULT TRUE,
  failed_attempts INT NOT NULL DEFAULT 0,
  locked_until    TIMESTAMPTZ
);

CREATE TABLE auth_logs (
  id         BIGSERIAL PRIMARY KEY,
  identity   VARCHAR(100),
  method     VARCHAR(20) NOT NULL CHECK (method IN ('password','totp','refresh','api_key','client_credentials','jwt')),
  success    BOOLEAN NOT NULL,
  reason     VARCHAR(50),                        -- cause de l'échec
  ip_address INET,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_logs_date ON auth_logs(created_at);

-- ===== Données métier (simulation des ventes) =====
CREATE TABLE customers (
  id         SERIAL PRIMARY KEY,
  full_name  VARCHAR(100) NOT NULL,
  email      VARCHAR(120) NOT NULL UNIQUE,
  wilaya     VARCHAR(50) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE products (
  id       SERIAL PRIMARY KEY,
  name     VARCHAR(100) NOT NULL UNIQUE,
  category VARCHAR(50) NOT NULL,
  price    NUMERIC(10,2) NOT NULL CHECK (price > 0)
);

CREATE TABLE orders (
  id             SERIAL PRIMARY KEY,
  customer_id    INT NOT NULL REFERENCES customers(id),
  order_date     TIMESTAMPTZ NOT NULL DEFAULT now(),
  status         VARCHAR(15) NOT NULL CHECK (status IN ('pending','paid','delivered','cancelled')),
  payment_method VARCHAR(15) NOT NULL CHECK (payment_method IN ('cash','cib','edahabia'))
);
CREATE INDEX idx_orders_date ON orders(order_date);
CREATE INDEX idx_orders_customer ON orders(customer_id);

CREATE TABLE order_items (
  order_id   INT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  product_id INT NOT NULL REFERENCES products(id),
  quantity   INT NOT NULL CHECK (quantity > 0),
  unit_price NUMERIC(10,2) NOT NULL,             -- prix au moment de l'achat
  PRIMARY KEY (order_id, product_id)
);
