__config() -> {
    'scope' -> 'global'
};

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
