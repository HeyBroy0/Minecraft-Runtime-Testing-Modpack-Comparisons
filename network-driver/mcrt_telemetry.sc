__config() -> {
    'scope' -> 'global'
};

// Server-side, monotonic-interval MSPT source for the isolated network run.
// In the main tick callback, Carpet's server_last_tick_times:0 is the most
// recently completed server tick duration in milliseconds. Every fifth tick
// is emitted with an epoch timestamp so the external sampler can select only
// samples inside the protocol driver's exact measurement window.
global_mcrt_last_sampled_tick = -1;

__on_tick() -> (
    current_tick = tick_time();
    if (current_tick % 5 == 0 && current_tick != global_mcrt_last_sampled_tick,
        global_mcrt_last_sampled_tick = current_tick;
        recent_tick_times = system_info('server_last_tick_times');
        if (length(recent_tick_times) == 100 && recent_tick_times:0 > 0,
            print(str(
                'MCRT_TICK_V1|%d|%d|%.3f',
                unix_time(),
                current_tick,
                recent_tick_times:0
            ))
        )
    )
);

// Carpet 26.3 event bridge. Every acknowledgement is sent only to the
// synthetic client whose action produced the corresponding server event.
mcrt_player_move(entity, velocity, old_pos, new_pos) ->
    print(entity, 'MCRT_ACK|movement');

__on_player_connects(player) ->
    entity_event(player, 'on_move', 'mcrt_player_move');

__on_player_switches_slot(player, from, to) ->
    print(player, 'MCRT_ACK|hotbar');

__on_player_interacts_with_block(player, hand, block, face, hitvec) ->
    print(player, 'MCRT_ACK|block');
