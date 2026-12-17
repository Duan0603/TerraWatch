-- Story 4.45: the demo citizen carried a real person's phone (set by V15). Use a fictitious number;
-- a real test phone belongs in .env or is typed in the app, never in shared data.
UPDATE core_schema.users SET phone_number = '0900000000'
WHERE user_id = '33333333-3333-3333-3333-333333333333';
