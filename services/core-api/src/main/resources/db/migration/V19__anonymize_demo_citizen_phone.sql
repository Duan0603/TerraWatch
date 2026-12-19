-- Story 4.45: the demo citizen carried a real person's phone (set by V15). No phone at all: any dialable
-- number could belong to a stranger who would get real, charged alert SMS. A test phone is typed in the app.
UPDATE core_schema.users SET phone_number = NULL
WHERE user_id = '33333333-3333-3333-3333-333333333333';
