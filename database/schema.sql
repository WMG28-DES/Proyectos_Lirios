PRAGMA foreign_keys = ON;

-- Reference data
CREATE TABLE IF NOT EXISTS flower (
    flower_name TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS farm (
    farm_name TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS supplier (
    supplier_name TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS bulb_size (
    size_label TEXT PRIMARY KEY,
    size_order INTEGER NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS calendar_week (
    week_id INTEGER PRIMARY KEY,
    year INTEGER NOT NULL,
    week_number INTEGER NOT NULL,
    start_date TEXT,
    end_date TEXT,
    UNIQUE(year, week_number)
);
CREATE TABLE IF NOT EXISTS calendar_day (
    calendar_date TEXT PRIMARY KEY,
    week_id INTEGER NOT NULL REFERENCES calendar_week(week_id),
    is_business_day INTEGER NOT NULL CHECK(is_business_day IN (0,1))
);

-- Business parameters
CREATE TABLE IF NOT EXISTS basket_capacity (
    size_label TEXT PRIMARY KEY REFERENCES bulb_size(size_label),
    bulbs_per_basket INTEGER NOT NULL CHECK(bulbs_per_basket > 0)
);
CREATE TABLE IF NOT EXISTS bulbs_per_bed (
    flower_name TEXT PRIMARY KEY REFERENCES flower(flower_name),
    bulbs_per_bed INTEGER NOT NULL CHECK(bulbs_per_bed > 0)
);
CREATE TABLE IF NOT EXISTS bed_availability (
    flower_name TEXT NOT NULL REFERENCES flower(flower_name),
    week_id INTEGER NOT NULL REFERENCES calendar_week(week_id),
    farm_name TEXT NOT NULL REFERENCES farm(farm_name),
    beds_available INTEGER NOT NULL CHECK(beds_available >= 0),
    PRIMARY KEY(flower_name, week_id, farm_name)
);
CREATE TABLE IF NOT EXISTS farm_priority (
    flower_name TEXT NOT NULL REFERENCES flower(flower_name),
    farm_name TEXT NOT NULL REFERENCES farm(farm_name),
    priority INTEGER NOT NULL CHECK(priority > 0),
    PRIMARY KEY(flower_name, farm_name),
    UNIQUE(flower_name, priority)
);
CREATE TABLE IF NOT EXISTS curve_type_by_week (
    flower_name TEXT NOT NULL REFERENCES flower(flower_name),
    week_id INTEGER NOT NULL REFERENCES calendar_week(week_id),
    crop_year INTEGER NOT NULL,
    curve_type TEXT NOT NULL,
    PRIMARY KEY(flower_name, week_id, crop_year)
);
CREATE TABLE IF NOT EXISTS harvest_curve (
    curve_id INTEGER PRIMARY KEY,
    farm_name TEXT REFERENCES farm(farm_name),
    flower_name TEXT NOT NULL REFERENCES flower(flower_name),
    variety_name TEXT NOT NULL,
    curve_type TEXT NOT NULL,
    start_day INTEGER,
    end_day INTEGER,
    span_days INTEGER,
    yield_factor REAL,
    UNIQUE(farm_name, flower_name, variety_name, curve_type)
);
CREATE TABLE IF NOT EXISTS harvest_curve_day (
    curve_id INTEGER NOT NULL REFERENCES harvest_curve(curve_id) ON DELETE CASCADE,
    day_number INTEGER NOT NULL CHECK(day_number BETWEEN 1 AND 30),
    production_share REAL NOT NULL CHECK(production_share >= 0),
    PRIMARY KEY(curve_id, day_number)
);

-- Supply, demand and planning inputs
CREATE TABLE IF NOT EXISTS bulb_allocation (
    flower_name TEXT NOT NULL REFERENCES flower(flower_name),
    color_group TEXT NOT NULL,
    variety_name TEXT NOT NULL,
    supplier_name TEXT NOT NULL REFERENCES supplier(supplier_name),
    size_label TEXT NOT NULL REFERENCES bulb_size(size_label),
    crop_year INTEGER NOT NULL,
    assigned_bulbs INTEGER NOT NULL CHECK(assigned_bulbs >= 0),
    PRIMARY KEY(variety_name, supplier_name, size_label, crop_year)
);
CREATE TABLE IF NOT EXISTS demand (
    flower_name TEXT NOT NULL REFERENCES flower(flower_name),
    week_id INTEGER NOT NULL REFERENCES calendar_week(week_id),
    color TEXT NOT NULL,
    required_quantity REAL NOT NULL CHECK(required_quantity >= 0),
    PRIMARY KEY(flower_name, week_id, color)
);

-- Versioned planting plans and projected flowering
CREATE TABLE IF NOT EXISTS planting_plan (
    planting_plan_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'Draft'
        CHECK(status IN ('Draft','Active','Superseded')),
    based_on_plan_id INTEGER REFERENCES planting_plan(planting_plan_id)
);
CREATE TABLE IF NOT EXISTS planting (
    planting_id INTEGER PRIMARY KEY,
    planting_plan_id INTEGER NOT NULL REFERENCES planting_plan(planting_plan_id),
    flower_name TEXT NOT NULL REFERENCES flower(flower_name),
    variety_name TEXT NOT NULL,
    supplier_name TEXT NOT NULL REFERENCES supplier(supplier_name),
    size_label TEXT NOT NULL REFERENCES bulb_size(size_label),
    crop_year INTEGER NOT NULL,
    farm_name TEXT NOT NULL REFERENCES farm(farm_name),
    planting_date TEXT NOT NULL REFERENCES calendar_day(calendar_date),
    planting_week_id INTEGER NOT NULL REFERENCES calendar_week(week_id),
    planned_bulbs INTEGER NOT NULL CHECK(planned_bulbs >= 0),
    planned_beds INTEGER NOT NULL CHECK(planned_beds >= 0),
    status TEXT NOT NULL DEFAULT 'Planned'
);
CREATE TABLE IF NOT EXISTS flowering_projection (
    planting_id INTEGER NOT NULL REFERENCES planting(planting_id) ON DELETE CASCADE,
    harvest_date TEXT NOT NULL REFERENCES calendar_day(calendar_date),
    harvest_week_id INTEGER NOT NULL REFERENCES calendar_week(week_id),
    projected_quantity REAL NOT NULL CHECK(projected_quantity >= 0),
    PRIMARY KEY(planting_id, harvest_date)
);

-- Container schedule, actual receipt and traceable bulb consumption
CREATE TABLE IF NOT EXISTS container_plan (
    container_plan_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'Draft'
        CHECK(status IN ('Draft','Active','Superseded'))
);
CREATE TABLE IF NOT EXISTS container (
    container_id INTEGER PRIMARY KEY,
    container_plan_id INTEGER NOT NULL REFERENCES container_plan(container_plan_id),
    container_number TEXT NOT NULL,
    arrival_week_id INTEGER NOT NULL REFERENCES calendar_week(week_id),
    destination_farm TEXT NOT NULL REFERENCES farm(farm_name),
    status TEXT NOT NULL DEFAULT 'Planned',
    UNIQUE(container_plan_id, container_number)
);
CREATE TABLE IF NOT EXISTS container_line (
    container_line_id INTEGER PRIMARY KEY,
    container_id INTEGER NOT NULL REFERENCES container(container_id) ON DELETE CASCADE,
    variety_name TEXT NOT NULL,
    supplier_name TEXT NOT NULL REFERENCES supplier(supplier_name),
    size_label TEXT NOT NULL REFERENCES bulb_size(size_label),
    crop_year INTEGER NOT NULL,
    planned_bulbs INTEGER NOT NULL CHECK(planned_bulbs >= 0),
    planned_baskets INTEGER NOT NULL CHECK(planned_baskets >= 0)
);
CREATE TABLE IF NOT EXISTS container_receipt (
    receipt_id INTEGER PRIMARY KEY,
    container_id INTEGER NOT NULL REFERENCES container(container_id),
    actual_arrival_date TEXT REFERENCES calendar_day(calendar_date),
    actual_bulbs INTEGER CHECK(actual_bulbs >= 0),
    actual_baskets INTEGER CHECK(actual_baskets >= 0),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS bulb_consumption (
    container_line_id INTEGER NOT NULL REFERENCES container_line(container_line_id),
    planting_id INTEGER NOT NULL REFERENCES planting(planting_id),
    consumed_bulbs INTEGER NOT NULL CHECK(consumed_bulbs >= 0),
    consumed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(container_line_id, planting_id)
);

-- Demand vs. projected flowering
CREATE VIEW IF NOT EXISTS vw_demand_vs_flowering AS
WITH projected AS (
    SELECT p.flower_name, fp.harvest_week_id AS week_id,
           SUM(fp.projected_quantity) AS projected_quantity
    FROM flowering_projection fp
    JOIN planting p ON p.planting_id = fp.planting_id
    JOIN planting_plan pp ON pp.planting_plan_id = p.planting_plan_id
    WHERE pp.status = 'Active'
    GROUP BY p.flower_name, fp.harvest_week_id
)
SELECT d.flower_name, d.week_id, d.color, d.required_quantity,
       COALESCE(pr.projected_quantity, 0) AS projected_quantity,
       COALESCE(pr.projected_quantity, 0) - d.required_quantity AS variance,
       CASE WHEN d.required_quantity = 0 THEN NULL
            ELSE 100.0 * COALESCE(pr.projected_quantity, 0) / d.required_quantity END
            AS coverage_percent
FROM demand d
LEFT JOIN projected pr
  ON pr.flower_name = d.flower_name AND pr.week_id = d.week_id;

-- Bed capacity use in the active planting plan
CREATE VIEW IF NOT EXISTS vw_bed_capacity_usage AS
WITH used AS (
    SELECT p.flower_name, p.farm_name, p.planting_week_id AS week_id,
           SUM(p.planned_beds) AS beds_planned
    FROM planting p
    JOIN planting_plan pp ON pp.planting_plan_id = p.planting_plan_id
    WHERE pp.status = 'Active'
    GROUP BY p.flower_name, p.farm_name, p.planting_week_id
)
SELECT a.flower_name, a.farm_name, a.week_id, a.beds_available,
       COALESCE(u.beds_planned, 0) AS beds_planned,
       a.beds_available - COALESCE(u.beds_planned, 0) AS beds_remaining
FROM bed_availability a
LEFT JOIN used u USING (flower_name, farm_name, week_id);

-- Bulb balances (planned and actual receipts kept separate)
CREATE VIEW IF NOT EXISTS vw_bulb_balance AS
WITH scheduled AS (
    SELECT cl.variety_name, cl.supplier_name, cl.size_label, cl.crop_year,
           SUM(cl.planned_bulbs) AS planned_bulbs
    FROM container_line cl
    GROUP BY cl.variety_name, cl.supplier_name, cl.size_label, cl.crop_year
), received AS (
    SELECT cl.variety_name, cl.supplier_name, cl.size_label, cl.crop_year,
           SUM(COALESCE(cr.actual_bulbs, 0)) AS actual_bulbs
    FROM container_line cl
    JOIN container_receipt cr ON cr.container_id = cl.container_id
    GROUP BY cl.variety_name, cl.supplier_name, cl.size_label, cl.crop_year
)
SELECT a.variety_name, a.supplier_name, a.size_label, a.crop_year,
       a.assigned_bulbs, COALESCE(s.planned_bulbs, 0) AS planned_bulbs,
       COALESCE(r.actual_bulbs, 0) AS actual_bulbs,
       a.assigned_bulbs - COALESCE(s.planned_bulbs, 0) AS balance_after_plan,
       a.assigned_bulbs - COALESCE(r.actual_bulbs, 0) AS balance_after_receipt
FROM bulb_allocation a
LEFT JOIN scheduled s USING (variety_name, supplier_name, size_label, crop_year)
LEFT JOIN received r USING (variety_name, supplier_name, size_label, crop_year);

-- Container rules: flags, not silent data correction.
CREATE VIEW IF NOT EXISTS vw_container_compliance AS
SELECT c.container_id, c.container_number, c.arrival_week_id,
       c.destination_farm, SUM(cl.planned_baskets) AS total_baskets,
       CASE WHEN SUM(cl.planned_baskets) <= 1050 THEN 1 ELSE 0 END AS within_basket_limit,
       MIN(provider_totals.provider_baskets) AS smallest_provider_basket_count,
       CASE WHEN MIN(provider_totals.provider_baskets) >= 250 THEN 1 ELSE 0 END
            AS meets_supplier_minimum
FROM container c
JOIN container_line cl ON cl.container_id = c.container_id
JOIN (
    SELECT container_id, supplier_name, SUM(planned_baskets) AS provider_baskets
    FROM container_line GROUP BY container_id, supplier_name
) provider_totals ON provider_totals.container_id = c.container_id
GROUP BY c.container_id, c.container_number, c.arrival_week_id, c.destination_farm;

-- Persistent audit trail shown in the welcome screen.
CREATE TABLE IF NOT EXISTS app_change_log (
    change_id INTEGER PRIMARY KEY,
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    category TEXT NOT NULL,
    description TEXT NOT NULL
);

-- Equivalencias de curva: variedad sin curva -> variedad cuya curva se usa (editable en Maestros).
-- Las semillas solo se insertan si la tabla esta vacia, para que borrar una fila no la reviva.
CREATE TABLE IF NOT EXISTS variety_curve_alias (
    flower_name TEXT NOT NULL,
    variety_name TEXT NOT NULL,
    curve_variety_name TEXT NOT NULL,
    PRIMARY KEY(flower_name, variety_name)
);
INSERT INTO variety_curve_alias(flower_name, variety_name, curve_variety_name)
SELECT * FROM (
    SELECT 'LILY/LILIUM ORIENTAL' AS f, 'KING SOLOMON' AS v, 'KING SALOMON' AS c
    UNION ALL SELECT 'LILY/LILIUM ORIENTAL DB', 'YOUNIGUE', 'YOUNIQUE'
    UNION ALL SELECT 'LILY/LILIUM ORIENTAL DB', 'ROSELILY CECILIA', 'ROSELILIE CECILIA'
    UNION ALL SELECT 'LILY/LILIUM ORIENTAL', 'LUCKY ANGEL', 'LUCKY ANGEL'
    UNION ALL SELECT 'LILY/LILIUM ORIENTAL', 'LUCKY ONE', 'LUCKY ONE'
) WHERE NOT EXISTS (SELECT 1 FROM variety_curve_alias);
