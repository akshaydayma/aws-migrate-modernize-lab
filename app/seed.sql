USE petcare;

INSERT INTO owners (first_name, last_name, phone, city) VALUES
 ('Asha',   'Verma',  '9810000001', 'Mumbai'),
 ('Rohit',  'Sharma', '9810000002', 'Hyderabad'),
 ('Meera',  'Nair',   '9810000003', 'Pune');

INSERT INTO pets (owner_id, name, species, birth_date) VALUES
 (1, 'Bruno', 'dog', '2020-03-14'),
 (1, 'Misty', 'cat', '2021-07-02'),
 (2, 'Coco',  'dog', '2019-11-21'),
 (3, 'Tweety','bird','2022-01-09');

INSERT INTO visits (pet_id, visit_date, description) VALUES
 (1, '2026-01-10', 'Annual vaccination'),
 (1, '2026-06-18', 'Skin allergy check'),
 (2, '2026-02-05', 'Dental cleaning'),
 (3, '2026-03-22', 'Limping on right leg, X-ray done');
