"""Credit and alternating-player cabinet controller for Defender.

The gameplay simulation belongs to World.  Each player has an independent
World so scores, humans, enemy population, wave progress, and rescue state are
retained across turns.  The cabinet only controls when a World is active.
"""

class Cabinet:
    def __init__(self, factory, max_credits=99, operator=None):
        self.factory = factory
        from operator_settings import FACTORY, COINAGE
        self.operator = dict(operator if operator is not None else FACTORY)
        self.coin_units = 0
        self.bonus_units = 0
        self.max_credits = max_credits
        self.credits = 0
        self.players = []
        self.active = 0
        self.running = False
        self.handoffs = 0
        self._pending_handoff = False
        self.player_prompt_ticks = 0

    @property
    def world(self):
        return self.players[self.active] if self.players else None

    @property
    def player_number(self):
        return self.active + 1

    def coin(self):
        # ROMC8 COINL: left-slot multiplier, CUNITC and optional CUNITB.
        # Key 5 is the left slot; factory CSELCT=3 is one coin per credit.
        from operator_settings import COINAGE
        mult,_,_,cost,bonus,min_units=COINAGE[self.operator['coinage_select']-1]
        self.coin_units += mult
        self.bonus_units += mult
        if self.coin_units < min_units:return self.credits
        count, self.coin_units = divmod(self.coin_units,cost)
        if bonus and self.bonus_units >= bonus:
            self.bonus_units=0
            self.coin_units=0  # ROMC8 COIN2 resets unused units on a bonus.
            count+=1
        self.credits=min(self.max_credits,self.credits+count)
        return self.credits

    def start(self, count):
        if count not in (1, 2) or self.running or (not self.operator.get('free_play') and self.credits < count):
            return False
        if not self.operator.get('free_play'):
            self.credits -= count
        self.players = [self.factory() for _ in range(count)]
        self.active = 0
        self.running = True
        self.handoffs = 0
        self._pending_handoff = False
        # DEFA7 START sets PDFLG=1; PLSTR3 displays PLYR1 at the initial
        # two-player start, just as at subsequent turn changes.
        self.player_prompt_ticks = 0x80 if count == 2 else 0
        return True

    def restart_attract(self):
        """Service shortcut: cancel current game but keep inserted credits."""
        self.players = []
        self.active = 0
        self.running = False
        self.handoffs = 0
        self._pending_handoff = False
        self.player_prompt_ticks = 0

    def update_after_step(self, previous_death):
        """Alternate after the death animation completes, not at first impact.

        If a final-enemy death awards a survivor bonus, that sequence must
        complete before switching players. The next call after bonus completion
        handles the handoff.  Single-player games never hand off.
        """
        if not self.running or len(self.players) != 2:
            return False
        w = self.world
        if previous_death and not w.death:
            self._pending_handoff = True
        if not getattr(self, '_pending_handoff', False):
            return False
        if w.death or getattr(w, 'bonus_age', 0):
            return False
        self._pending_handoff = False
        other = 1 - self.active
        if not self.players[other].done:
            self.active = other
            self.handoffs += 1
            # DEFA7 PLSTR3/PLS00: display PLYR1/PLYR2 for $80 ticks.
            self.player_prompt_ticks = 0x80
            return True
        return False

    def tick_player_prompt(self):
        """Advance PLSTR3/PLS00 prompt without advancing either player world."""
        if self.player_prompt_ticks <= 0:
            return False
        self.player_prompt_ticks -= 1
        return True

    @property
    def game_over(self):
        return self.running and all(w.done for w in self.players)
