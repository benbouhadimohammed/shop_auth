-- 1. Chiffre d'affaires total, nombre de commandes, panier moyen
SELECT SUM(total) AS chiffre_affaires, COUNT(*) AS nb_commandes, ROUND(AVG(total), 2) AS panier_moyen
FROM (SELECT o.id, SUM(i.quantity * i.unit_price) AS total
      FROM orders o JOIN order_items i ON i.order_id = o.id
      WHERE o.status IN ('paid','delivered') GROUP BY o.id) t;

-- 2. Ventes par mois
SELECT to_char(o.order_date, 'YYYY-MM') AS mois, SUM(i.quantity * i.unit_price) AS ventes
FROM orders o JOIN order_items i ON i.order_id = o.id
WHERE o.status IN ('paid','delivered')
GROUP BY mois ORDER BY mois;

-- 3. Top 5 des produits
SELECT p.name, SUM(i.quantity) AS quantite, SUM(i.quantity * i.unit_price) AS ventes
FROM order_items i
JOIN products p ON p.id = i.product_id
JOIN orders o ON o.id = i.order_id
WHERE o.status IN ('paid','delivered')
GROUP BY p.name ORDER BY ventes DESC LIMIT 5;

-- 4. Ventes par wilaya
SELECT c.wilaya, SUM(i.quantity * i.unit_price) AS ventes
FROM customers c
JOIN orders o ON o.customer_id = c.id
JOIN order_items i ON i.order_id = o.id
WHERE o.status IN ('paid','delivered')
GROUP BY c.wilaya ORDER BY ventes DESC;

-- 5. Commandes par statut
SELECT status, COUNT(*) AS nb FROM orders GROUP BY status ORDER BY nb DESC;

-- 6. Commandes suspectes (quantité anormale)
SELECT o.id, o.customer_id, o.order_date, SUM(i.quantity) AS articles,
       SUM(i.quantity * i.unit_price) AS montant
FROM orders o JOIN order_items i ON i.order_id = o.id
GROUP BY o.id HAVING SUM(i.quantity) >= 20
ORDER BY montant DESC LIMIT 20;
