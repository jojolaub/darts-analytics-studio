-- Optional seed data: calibrated stochastic bot profiles for instant solo play
insert into public.players (external_id, name, country, is_bot, bot_target_avg, source)
values
    ('bot_avg_60', 'Bot 60 (Club)', 'INT', true, 60.00, 'seed'),
    ('bot_avg_75', 'Bot 75 (County)', 'INT', true, 75.00, 'seed'),
    ('bot_avg_90', 'Bot 90 (ProTour)', 'INT', true, 90.00, 'seed'),
    ('bot_avg_102', 'Bot 102 (Premier)', 'INT', true, 102.00, 'seed')
on conflict (external_id) do nothing;
