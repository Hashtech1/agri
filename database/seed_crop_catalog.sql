-- =====================================================================================================================
--  OPTIONAL: fill the crop catalog (37 crops with Kinyarwanda names where well known).
--  The system does this by itself the first time it starts, so you only need this file if you want the crops
--  visible in pgAdmin before the first start. Safe to run more than once. Existing rows are never overwritten.
--  DRAFT Kinyarwanda names: ask a Kinyarwanda speaker to review them (Admin Console > Crop catalog).
-- =====================================================================================================================
insert into public.crop_catalog (key, name_en, name_rw, category) values
    ('rice', 'Rice', 'Umuceri', 'cereal'),
    ('maize', 'Maize', 'Ibigori', 'cereal'),
    ('chickpea', 'Chickpea', null, 'legume'),
    ('kidneybeans', 'Kidney beans', 'Ibishyimbo', 'legume'),
    ('pigeonpeas', 'Pigeon peas', null, 'legume'),
    ('mothbeans', 'Moth beans', null, 'legume'),
    ('mungbean', 'Mung bean', null, 'legume'),
    ('blackgram', 'Black gram', null, 'legume'),
    ('lentil', 'Lentil', null, 'legume'),
    ('pomegranate', 'Pomegranate', null, 'fruit'),
    ('banana', 'Banana', 'Igitoki', 'fruit'),
    ('mango', 'Mango', 'Umwembe', 'fruit'),
    ('grapes', 'Grapes', 'Imizabibu', 'fruit'),
    ('watermelon', 'Watermelon', null, 'fruit'),
    ('muskmelon', 'Muskmelon', null, 'fruit'),
    ('apple', 'Apple', null, 'fruit'),
    ('orange', 'Orange', 'Icunga', 'fruit'),
    ('papaya', 'Papaya', 'Ipapayi', 'fruit'),
    ('coconut', 'Coconut', null, 'fruit'),
    ('cotton', 'Cotton', 'Ipamba', 'fibre'),
    ('jute', 'Jute', null, 'fibre'),
    ('coffee', 'Coffee', 'Ikawa', 'cash crop'),
    ('beans', 'Beans', 'Ibishyimbo', 'legume'),
    ('cassava', 'Cassava', 'Imyumbati', 'tuber'),
    ('sweet potato', 'Sweet potato', 'Ibijumba', 'tuber'),
    ('irish potato', 'Irish potato', 'Ibirayi', 'tuber'),
    ('sorghum', 'Sorghum', 'Amasaka', 'cereal'),
    ('tomato', 'Tomato', 'Inyanya', 'vegetable'),
    ('cabbage', 'Cabbage', 'Amashu', 'vegetable'),
    ('carrot', 'Carrot', 'Karoti', 'vegetable'),
    ('onion', 'Onion', 'Ibitunguru', 'vegetable'),
    ('pepper', 'Pepper', 'Urusenda', 'vegetable'),
    ('soybean', 'Soybean', 'Soya', 'legume'),
    ('wheat', 'Wheat', 'Ingano', 'cereal'),
    ('tea', 'Tea', 'Icyayi', 'cash crop'),
    ('avocado', 'Avocado', 'Avoka', 'fruit'),
    ('pineapple', 'Pineapple', 'Inanasi', 'fruit')
on conflict (key) do nothing;
