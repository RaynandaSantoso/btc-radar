create table public.btc_episodes (
    start_date    date primary key,
    end_date      date not null,
    direction     text not null check (direction in ('up', 'down')),
    movement_pct  double precision not null,
    max_score     double precision not null,
    flagged_days  integer not null check (flagged_days > 0),
    explanation   text,
    sources       jsonb,
    reported_at   timestamptz,
    created_at    timestamptz not null default now(),
    check (end_date >= start_date)
);

alter table public.btc_episodes enable row level security;

create index btc_episodes_unreported_idx
    on public.btc_episodes (start_date)
    where reported_at is null;
