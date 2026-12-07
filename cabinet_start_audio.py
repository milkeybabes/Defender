"""Arcade coin-operated start-sound dispatch (DEFA7 ST1/ST2 -> SNDLD).

Keep game-start music separate from the lower-priority ship appearance sound.
The main 6809 sound sequencer handles its own 16-ms timing and priorities.
"""

START_EVENTS = {1: 'start_one', 2: 'start_two'}

def begin_start_sound(sound_engine, player_count):
    """Dispatch the source-defined start sound immediately after accepting credits.

    Returns the named event to watch before letting the ship appearance cue play.
    """
    event = START_EVENTS[player_count]
    sound_engine.reset()
    if not sound_engine.request(event):
        raise RuntimeError(f'Game-start sound {event} rejected after reset')
    # Send the first sound command now, not after a later gameplay frame.
    sound_engine.tick(())
    return event


def start_sound_completed(sound_engine, start_event):
    """True after SNDSEQ is no longer dispatching the start command."""
    return sound_engine.seq.current != start_event
