create extension if not exists pgcrypto;

create table if not exists public.profiles (
    id uuid primary key references auth.users (id) on delete cascade,
    full_name text,
    role text not null default 'operaciones' check (role in ('admin', 'operaciones', 'compras', 'consulta')),
    is_active boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.locations (
    id uuid primary key default gen_random_uuid(),
    code text not null unique,
    name text not null,
    dux_deposit_id integer,
    is_active boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.suppliers (
    id uuid primary key default gen_random_uuid(),
    name text not null unique,
    normalized_name text not null unique,
    whatsapp text,
    contact_channel text,
    active_weeks smallint[] not null default '{}',
    is_active boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.products (
    id uuid primary key default gen_random_uuid(),
    sku text not null unique,
    name text not null,
    unit_type text not null default 'unit' check (unit_type in ('unit', 'fraction')),
    dux_item_id text,
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.product_suppliers (
    id uuid primary key default gen_random_uuid(),
    product_id uuid not null references public.products (id) on delete cascade,
    supplier_id uuid not null references public.suppliers (id) on delete restrict,
    priority smallint not null check (priority in (1, 2)),
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    unique (product_id, priority),
    unique (product_id, supplier_id)
);

create table if not exists public.product_location_settings (
    id uuid primary key default gen_random_uuid(),
    product_id uuid not null references public.products (id) on delete cascade,
    location_id uuid not null references public.locations (id) on delete cascade,
    ideal_stock numeric(12, 2) not null default 0,
    is_enabled boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (product_id, location_id)
);

create table if not exists public.sync_runs (
    id uuid primary key default gen_random_uuid(),
    source text not null check (source in ('dux', 'bridge_v413', 'historical_import')),
    status text not null check (status in ('running', 'success', 'failed', 'partial')),
    started_at timestamptz not null default now(),
    finished_at timestamptz,
    stats jsonb not null default '{}'::jsonb,
    error_text text
);

create table if not exists public.stock_snapshots (
    id uuid primary key default gen_random_uuid(),
    product_id uuid not null references public.products (id) on delete cascade,
    location_id uuid not null references public.locations (id) on delete cascade,
    sync_run_id uuid references public.sync_runs (id) on delete set null,
    stock_real numeric(12, 2) not null default 0,
    unit_cost numeric(12, 2),
    source text not null check (source in ('dux', 'manual_import', 'adjustment')),
    captured_at timestamptz not null default now()
);

create table if not exists public.purchase_orders (
    id uuid primary key default gen_random_uuid(),
    order_type text not null check (order_type in ('weekly', 'extraordinary')),
    status text not null check (status in ('draft', 'review', 'generated', 'sent', 'cancelled')),
    location_id uuid not null references public.locations (id) on delete restrict,
    supplier_id uuid not null references public.suppliers (id) on delete restrict,
    created_by uuid references public.profiles (id) on delete set null,
    reference_date date not null,
    week_cycle smallint check (week_cycle in (1, 2, 3, 4)),
    threshold numeric(5, 2) not null default 0.30,
    total_estimated numeric(12, 2) not null default 0,
    total_items integer not null default 0,
    export_storage_path text,
    notes text,
    created_at timestamptz not null default now()
);

create table if not exists public.purchase_order_items (
    id uuid primary key default gen_random_uuid(),
    purchase_order_id uuid not null references public.purchase_orders (id) on delete cascade,
    product_id uuid not null references public.products (id) on delete restrict,
    suggested_qty numeric(12, 2) not null default 0,
    final_qty numeric(12, 2) not null default 0,
    stock_real numeric(12, 2) not null default 0,
    ideal_stock numeric(12, 2) not null default 0,
    unit_cost numeric(12, 2),
    reason text,
    created_at timestamptz not null default now(),
    unique (purchase_order_id, product_id)
);

insert into public.locations (code, name, dux_deposit_id)
values
    ('san-jorge', 'San Jorge', 10752),
    ('el-trebol', 'El Trebol', 10754)
on conflict (code) do nothing;
