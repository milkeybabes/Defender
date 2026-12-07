"""Defender native flight demonstrator. Run with pygame-ce on Windows."""
import argparse, time, csv
from pathlib import Path
from flight import Flight,RATE
from inhabitants import World
from controls import load_bindings, resolve_bindings, flight_inputs
from render import draw,W,H
from avi_capture import AVI,CaptureChannel,rgb_to_bgr
from cabinet import Cabinet
from high_scores import HighScores, high_score_rgb
from operator_settings import FACTORY, load as load_operator, OperatorMenu, should_open_menu
from display_shell import Presentation

def sample(f,t):
    return dict(thrust=t<400 or 480<t<800,up=80<t<130,down=260<t<310,reverse=t==400,fire=t%20==0)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--audio-debug',action='store_true',help='print actual mixer format and opening sound playback diagnostics');ap.add_argument('--no-boot-sound',action='store_true',help='mute only the two attract power-on/intro sweep cues');ap.add_argument('--skip-title',action='store_true',help='bypass the arcade attract sequence');ap.add_argument('--scale',type=int,default=3,choices=range(1,7));ap.add_argument('--fullscreen',action='store_true');ap.add_argument('--no-sound',action='store_true');ap.add_argument('--no-startup-cue',action='store_true',help='disable the approved V07 appearance cue at a fresh game start');ap.add_argument('--audio-timing',action='store_true',help='use native Defender command sequencer (also default)');ap.add_argument('--legacy-audio',action='store_true',help='old V07 gameplay sound routing (comparison fallback)')
    ap.add_argument('--avi',metavar='FILE');ap.add_argument('--record-attract',action='store_true',help='record the original attract loop with --avi instead of skipping to gameplay');ap.add_argument('--avi-frames',type=int,default=0);ap.add_argument('--trace',metavar='CSV');ap.add_argument('--demo',action='store_true',help='deterministic flight sequence for comparison')
    ap.add_argument('--controls',type=Path,metavar='JSON',help='keyboard mapping file (default: controls.json beside game.py)')
    ap.add_argument('--flight-only',action='store_true',help='original empty planet flight lab');ap.add_argument('--invincible',action='store_true',help='disable player deaths for testing');ap.add_argument('--rescue-test',action='store_true',help='start with a nearby abducting Lander');ap.add_argument('--death-test',action='store_true',help='start with the player death effect for visual comparison');ap.add_argument('--collision-test',action='store_true',help='ship and Lander collide at startup to inspect both explosion sequences');ap.add_argument('--mutant-test',action='store_true',help='two Mutants with late wave-one speed for testing');ap.add_argument('--explosion-test',action='store_true',help='stationary Lander and Mutant for laser/explosion inspection');ap.add_argument('--human-test',action='store_true',help='two isolated humanoid targets for explosion inspection');ap.add_argument('--planet-test',action='store_true',help='last human directly in firing line');ap.add_argument('--baiter-test',action='store_true',help='Baiter timer close to expiry');ap.add_argument('--power-test',action='store_true',help='visible and off-screen bomb targets');ap.add_argument('--wave',type=int,choices=range(1,256),default=1,help='start directly at selected wave (1-255)');ap.add_argument('--swarm-test',action='store_true',help='isolated nearby Pod for testing original Swarmer passes');ap.add_argument('--difficulty',type=int,choices=range(100),default=None,help='override factory-relative WDELT offset for testing');ap.add_argument('--ceiling',type=int,choices=range(100),default=None,help='override operator difficulty ceiling for testing');ap.add_argument('--respawn-test',action='store_true',help='mixed wave-three population followed by a forced death');ap.add_argument('--clock-test',action='store_true',help='start at 989900 with next replay at 990000');args=ap.parse_args();import pygame as pg
    pg.mixer.pre_init(48000,-16,1,256,allowedchanges=0);pg.init()
    try:
        control_path=args.controls or Path(__file__).with_name('controls.json')
        if args.controls is not None and not control_path.is_file():
            raise ValueError(f'file not found: {control_path}')
        bindings=resolve_bindings(pg,load_bindings(control_path))
    except (ValueError,OSError) as e:
        pg.quit();ap.error(f'keyboard configuration: {e}')
    # Presentation-only output: F10 bezel, F11 fullscreen; logical game frame unchanged.
    presentation=Presentation(pg,scale=args.scale,fullscreen=args.fullscreen)
    win=presentation.screen
    muted=args.no_sound;pause=False;debug=False;channel=None;sfx={};playing='';sound_timing=None
    lab=None
    if not args.no_sound:
        try:
            from audio import laser,thrust,appear,death_sound,lightning,terrain_sound,smart_bomb_sound
            if not pg.mixer.get_init():pg.mixer.init(48000,-16,1,256,allowedchanges=0)
            actual=pg.mixer.get_init()
            if actual!=(48000,-16,1):
                raise pg.error(f"Unsupported audio mixer format {actual}; Williams PCM requires 48000 Hz, 16-bit signed, mono")
            if args.audio_debug:print(f"Opening audio: mixer={actual}, channels={pg.mixer.get_num_channels()}")
            channel=CaptureChannel(pg.mixer.Channel(0));sfx={'laser':pg.mixer.Sound(buffer=laser()),'thrust':pg.mixer.Sound(buffer=thrust()),'appear':pg.mixer.Sound(buffer=appear()),'death':pg.mixer.Sound(buffer=death_sound()),'terrain':pg.mixer.Sound(buffer=lightning(1,1,3)),'terrain_end':pg.mixer.Sound(buffer=terrain_sound()),'smart_bomb':pg.mixer.Sound(buffer=smart_bomb_sound())}
            from defender_boot_audio import boot_pcm
            sfx['boot']=pg.mixer.Sound(buffer=boot_pcm())
            from sound_test import SoundLab
            lab=SoundLab(pg.mixer.Sound,channel,sfx)
            if not args.legacy_audio:
                from defender_runtime_audio import DefenderSound
                sound_timing=DefenderSound(channel,pg.mixer.Sound)
        except pg.error as e:print('Audio unavailable:',e)
    capture=AVI(args.avi,W,H) if args.avi else None
    tr=open(args.trace,'w',newline='') if args.trace else None;writer=csv.writer(tr) if tr else None
    if writer:writer.writerow(['tick','BGL','PLAX16','PLAXV','PLAY16','PLAYV','PLABX','direction','BGDELT'])
    settings_path=Path(__file__).with_name('defender_settings.json')
    try:
        operator=load_operator(settings_path)
        operator_can_save=True
    except ValueError as e:
        print(f'Defender: operator settings invalid ({e}); using factory defaults; file not modified')
        operator=dict(FACTORY)
        operator_can_save=False
    operator_menu=None
    def make():
        if args.flight_only or args.demo:return Flight()
        test_mode=any((args.rescue_test,args.mutant_test,args.explosion_test,args.human_test,args.planet_test,args.baiter_test,args.power_test,args.death_test,args.swarm_test,args.collision_test))
        w=World(args.invincible,progression=not test_mode)
        if isinstance(w,World):
            w.lives=operator['number_of_ships']
            w.bonus_interval=operator['bonus_ship_level']
            w.next_bonus=w.bonus_interval
            w.restore_every=operator['restore_wave']
        if not test_mode:
            # Verified V19ag progression corresponds to the source's GA1=5
            # baseline. Preserve it, applying GA1 differences as extra deltas.
            w.initial_difficulty=(args.difficulty if args.difficulty is not None else max(0,operator['initial_difficulty']-5))
            w.difficulty_ceiling=(args.ceiling if args.ceiling is not None else operator['difficulty_ceiling'])
            if args.wave!=1:w.start_wave(args.wave)
            elif w.initial_difficulty:w.load_wave_parameters(1)
            if args.clock_test:w.score=989900;w.next_bonus=990000
        if args.rescue_test:w.rescue_test()
        if args.mutant_test:w.mutant_test()
        if args.explosion_test:w.explosion_test()
        if args.human_test:w.human_test()
        if args.planet_test:w.planet_test()
        if args.baiter_test:w.baiter_test()
        if args.power_test:w.power_test()
        if args.death_test:w.lose_life()
        if args.collision_test:
            from inhabitants import Actor
            w.reserve=2;w.enemies=[Actor('lander',w.plabx,w.screen_y<<8,state='seek')]
            w._test_collision_pending=True  # trigger during first tick so death sound plays
        if args.swarm_test:w.swarm_test()
        if args.respawn_test:w.respawn_test()
        return w
    def play_start_appearance():
        # Original native V07 $15 appearance synthesis, already approved by
        # listening. This is the *appearance cue*, not a claim that the $0A
        # game-start GWAVE or a separate Williams boot jingle was reproduced.
        nonlocal playing
        if channel and isinstance(f,World) and not args.no_startup_cue and not args.collision_test and not args.death_test:
            if sound_timing:sound_timing.play_approved_appearance()
            else:channel.play(sfx['appear']);playing='appear'
    def play_boot_sweep():
        if channel and not args.no_boot_sound and 'boot' in sfx:
            channel.play(sfx['boot'])
            channel.set_volume(0 if muted else 1)
            if args.audio_debug: print(f"Boot playback: title_tick={title_tick}, len={sfx['boot'].get_length():.4f}s, busy={channel.get_busy()}, muted={muted}")

    cabinet=Cabinet(make,operator=operator)
    high_scores=HighScores.from_file(settings_path)
    score_entry_active=False
    def play_hall_tune():
        """AMODE1 HALL1B/HALL2: $24 organ select, then $3D/$3E tune."""
        if not channel or high_scores.current is None:return
        from hall_organ import organ_pcm
        top=high_scores.current.score>high_scores.today[0][1]
        key='hall_toccata' if top else 'hall_phantom'
        if key not in sfx:
            sfx[key]=pg.mixer.Sound(buffer=organ_pcm(top))
        channel.play(sfx[key])
        channel.set_volume(0 if muted else 1)
        if args.audio_debug:
            print(f"Hall organ: {'Toccata $3D' if top else 'Phantom $3E'} for player {high_scores.current.player}")
    f=make()  # unused in normal coin-operated attract; active in test modes
    # Present the original source-derived Williams attract sequence on normal
    # boot. Explicit test/capture modes start directly in gameplay.
    title_requested=not (args.skip_title or args.demo or args.flight_only or (args.avi and not args.record_attract) or
        args.trace or args.wave!=1 or args.clock_test or args.respawn_test or
        any((args.rescue_test,args.mutant_test,args.explosion_test,args.human_test,
             args.planet_test,args.baiter_test,args.power_test,args.death_test,
             args.swarm_test,args.collision_test)))
    title_active=bool(title_requested)
    title_tick=0
    game_over_ticks=0
    pending_start_sound=None
    if not title_requested:
        # Explicit command-line test/capture modes deliberately bypass credits.
        cabinet.players=[f];cabinet.running=True
    if title_active:
        from attract_mode import attract_rgb, BOOT
        frame=attract_rgb(title_tick,credits=cabinet.credits,high_scores=high_scores)
        play_boot_sweep()
    else:
        play_start_appearance()
        frame=draw(f)
    clock=pg.time.Clock();acc=0.;running=True;font=pg.font.Font(None,18);start=time.perf_counter()
    try:
        while running:
            dt=min(.1,clock.tick(240)/1000);acc+=dt
            for e in pg.event.get():
                if e.type==pg.QUIT:running=False
                elif e.type==pg.VIDEORESIZE and not presentation.fullscreen:
                    presentation.resize(e.size)
                    win=presentation.screen
                elif e.type==pg.KEYDOWN:
                    # Display controls are independent of operator/sound/initials screens.
                    if e.key==pg.K_F10:
                        presentation.toggle_bezel();win=presentation.screen
                        continue
                    if e.key==pg.K_F11:
                        presentation.toggle_fullscreen();win=presentation.screen
                        continue
                    if operator_menu is not None:
                        if e.key in (pg.K_ESCAPE,pg.K_F1):
                            operator=dict(operator_menu.settings)
                            cabinet.operator=dict(operator)
                            operator_menu=None
                            acc=0.0
                        elif e.key in (pg.K_a,pg.K_UP):operator_menu.move(-1)
                        elif e.key in (pg.K_z,pg.K_DOWN):operator_menu.move(1)
                        elif e.key==pg.K_LEFT:operator_menu.change(-1)
                        elif e.key==pg.K_RIGHT:operator_menu.change(1)
                        elif e.key==pg.K_r:operator_menu.reset()
                        if operator_menu is not None:frame=operator_menu.render()
                        else:frame=attract_rgb(title_tick,credits=cabinet.credits,high_scores=high_scores)
                        continue
                    if lab and lab.open:
                        if e.key in (pg.K_ESCAPE,pg.K_F2):lab.close()
                        elif e.key==pg.K_UP:lab.move(-1)
                        elif e.key==pg.K_DOWN:lab.move(1)
                        elif e.key==pg.K_PAGEUP:lab.move(-10)
                        elif e.key==pg.K_PAGEDOWN:lab.move(10)
                        elif e.key==pg.K_TAB:lab.toggle()
                        elif e.key==pg.K_g:lab.toggle_window()
                        elif e.key in (pg.K_RETURN,pg.K_KP_ENTER):lab.audition()
                        elif e.key==pg.K_SPACE:channel.stop()
                        continue
                    if e.key==pg.K_ESCAPE:running=False
                    elif score_entry_active:
                        # Controls are polled in the logic loop; other keys cannot
                        # interrupt HALLOF entry, except screenshot and mute.
                        if e.key==pg.K_F12:
                            from screenshot_capture import next_screenshot_path
                            pg.image.save(pg.image.frombytes(frame,(W,H),'RGB'),str(next_screenshot_path()))
                        elif e.key==pg.K_F6:
                            muted=not muted
                            if channel:channel.set_volume(0 if muted else 1)
                        continue
                    elif should_open_menu(e.key, pg.K_F1, title_active=title_active,
                                          title_requested=title_requested,
                                          score_entry_active=score_entry_active,
                                          paused=pause):
                        operator_menu=OperatorMenu(operator, settings_path,
                                                   save_enabled=operator_can_save)
                        frame=operator_menu.render()
                        acc=0.0
                    elif e.key in (pg.K_5, pg.K_KP5) and title_requested:
                        cabinet.coin()
                        # Original DEFA7 coin entry: priority $FF, command $19.
                        # The attract loop must advance SNDSEQ too, otherwise
                        # no sound command ever reaches the 6808 synth.
                        if sound_timing:
                            sound_timing.request('coin')
                            sound_timing.tick(())
                            channel.set_volume(0 if muted else 1)
                        elif channel:
                            from defender_full_audio import pcm
                            if 'coin' not in sfx:sfx['coin']=pg.mixer.Sound(buffer=pcm(0x19,seconds=4))
                            channel.play(sfx['coin']);channel.set_volume(0 if muted else 1)
                        frame=attract_rgb(title_tick,credits=cabinet.credits,high_scores=high_scores) if title_active else frame
                        if args.audio_debug: print(f"Cabinet: coin inserted; credits={cabinet.credits}")
                    elif e.key in (pg.K_1, pg.K_2, pg.K_KP1, pg.K_KP2) and title_requested and title_active:
                        requested = 1 if e.key in (pg.K_1, pg.K_KP1) else 2
                        if cabinet.start(requested):
                            title_active=False
                            f=cabinet.world
                            if sound_timing and channel:
                                from cabinet_start_audio import begin_start_sound
                                pending_start_sound=begin_start_sound(sound_timing,requested)
                                channel.set_volume(0 if muted else 1)
                            elif channel:
                                # Legacy-audio comparison mode: play the same source command,
                                # rather than incorrectly substituting the ship appearance.
                                from defender_runtime_audio import sound_bytes
                                from defender_sound_sequences import ticks_for
                                event='start_one' if requested==1 else 'start_two'
                                command=0x0A if requested==1 else 0x0B
                                key='cabinet_'+event
                                if key not in sfx:
                                    sfx[key]=pg.mixer.Sound(buffer=sound_bytes(command,ticks_for(event)))
                                channel.play(sfx[key]);channel.set_volume(0 if muted else 1)
                            frame=draw(f,player=cabinet.player_number,
                                       other_world=cabinet.players[1-cabinet.active] if len(cabinet.players)==2 else None,
                                       credits=None,player_prompt=bool(cabinet.player_prompt_ticks))
                            acc=0.0
                            if args.audio_debug: print(f"Cabinet: {requested} player start; credits={cabinet.credits}")
                    elif title_active and e.key in (pg.K_RETURN,pg.K_KP_ENTER):
                        # Enter is the configured FIRE key, not a free game start.
                        pass
                    elif e.key==pg.K_F2 and lab:
                        lab.begin()
                        if sound_timing:sound_timing.reset()
                        elif channel:channel.stop()
                        playing=''
                    elif e.key==pg.K_F3:
                        if title_requested:
                            cabinet.restart_attract();title_active=True;title_tick=0
                        else:
                            f=make();cabinet.players=[f];cabinet.active=0
                        playing=''
                        pending_start_sound=None
                        if sound_timing:sound_timing.reset()
                        elif channel:channel.stop()
                        if not title_active: play_start_appearance()
                        else: play_boot_sweep()
                    elif e.key==pg.K_F5:pause=not pause;channel.pause() if channel and pause else channel.unpause() if channel else None
                    elif e.key==pg.K_F6:muted=not muted;channel.set_volume(0 if muted else 1) if channel else None
                    elif e.key==pg.K_F4:debug=not debug
                    elif e.key==pg.K_F12:
                        from screenshot_capture import next_screenshot_path
                        screenshot_path=next_screenshot_path()
                        pg.image.save(pg.image.frombytes(frame,(W,H),'RGB'), str(screenshot_path))
                        print(f'Screenshot: {screenshot_path}')
            keys=pg.key.get_pressed()
            if pause or (lab and lab.open) or operator_menu is not None:acc=0
            while not pause and not (lab and lab.open) and operator_menu is None and acc>=1/RATE:
                acc-=1/RATE
                if score_entry_active:
                    old_entry=high_scores.current
                    high_scores.step(up=bool(keys[pg.K_a]),down=bool(keys[pg.K_z]),
                                     fire=bool(keys[pg.K_RETURN] or keys[pg.K_KP_ENTER]))
                    if high_scores.current is None:
                        score_entry_active=False
                        cabinet.restart_attract()
                        title_active=True
                        # AMODE1 HALL13 jumps straight to HALDIS after initials
                        # entry; show the updated Hall of Fame first, not the
                        # Williams logo opening.  The existing attract clock
                        # then advances to the next demo as usual.
                        from attract_mode import FPS
                        title_tick=BOOT+round(18*FPS)
                        # HALL13 -> HALDIS: do not truncate the autonomous 6808
                        # organ performance when the table replaces initials.
                        frame=attract_rgb(title_tick,credits=cabinet.credits,high_scores=high_scores)
                    else:
                        if high_scores.current is not old_entry:play_hall_tune()
                        frame=high_score_rgb(high_scores.current,cabinet.credits)
                    continue
                if title_active:
                    title_tick+=1
                    if title_tick == BOOT:
                        play_boot_sweep()
                    if sound_timing and sound_timing.seq.current=='coin':
                        sound_timing.tick(())
                        channel.set_volume(0 if muted else 1)
                    frame=attract_rgb(title_tick,credits=cabinet.credits,high_scores=high_scores)
                    continue
                if cabinet.player_prompt_ticks:
                    # Source PLSTR3: stop world updates while PLYR1/PLYR2 is
                    # displayed for $80 game ticks; this is not a new life loss.
                    frame=draw(f,player=cabinet.player_number,
                               other_world=cabinet.players[1-cabinet.active],
                               credits=None,
                               player_prompt=True)
                    cabinet.tick_player_prompt()
                    # The 6808 command scheduler keeps running while the 6809
                    # holds the player prompt. No world/gameplay events occur.
                    if sound_timing and channel:
                        sound_timing.tick(())
                        channel.set_volume(0 if muted else 1)
                    continue
                controls=sample(f,f.tick) if args.demo else flight_inputs(keys,bindings,isinstance(f,World),reverse_alternate=pg.K_TAB)
                old=f.last_fire
                old_death=getattr(f,'death',0)
                f.step(**controls)
                if cabinet.update_after_step(old_death):
                    f=cabinet.world
                    if sound_timing:sound_timing.reset()
                    elif channel:channel.stop()
                    playing=''
                    # Source PLSTR3/PLS00 holds PLAYER ONE/TWO before PLRES.
                    controls=dict.fromkeys(controls,False)
                    old=False
                frame=draw(f,controls['thrust'],player=cabinet.player_number,other_world=cabinet.players[1-cabinet.active] if len(cabinet.players)==2 else None,credits=None)
                if title_requested and cabinet.game_over:
                    game_over_ticks += 1
                    if game_over_ticks >= round(3*RATE):
                        if high_scores.begin(cabinet.players):
                            score_entry_active=True
                            game_over_ticks=0
                            if sound_timing:sound_timing.reset()
                            elif channel:channel.stop()
                            play_hall_tune()
                            frame=high_score_rgb(high_scores.current,cabinet.credits)
                            continue
                        cabinet.restart_attract()
                        pending_start_sound=None
                        title_active=True
                        # Return to AMODE1 logo cycle, not the one-time
                        # power-on RAM/ROM diagnostics shown on cold boot.
                        from attract_mode import BOOT
                        title_tick=BOOT
                        game_over_ticks=0
                        if sound_timing:sound_timing.reset()
                        elif channel:channel.stop()
                        frame=attract_rgb(title_tick,credits=cabinet.credits,high_scores=high_scores)
                        continue
                else:
                    game_over_ticks=0
                if channel and sound_timing:
                    sound_timing.tick(getattr(f,'events',()),
                        fire=bool(controls['fire'] and not old and len(f.lasers)),
                        thrust=bool(controls['thrust'] and not getattr(f,'hyper_age',0) and not getattr(f,'bonus_age',0)),
                        alive=bool(not getattr(f,'death',0) and not getattr(f,'respawn_wait',0) and not getattr(f,'done',False)))
                    # The one/two-player jingle has priority $F0. Do not play
                    # the $15 appearance sound over it on the start-key frame.
                    # Allow the existing approved appearance cue once the
                    # original SNDSEQ command window has elapsed.
                    if pending_start_sound:
                        from cabinet_start_audio import start_sound_completed
                        if (start_sound_completed(sound_timing,pending_start_sound)
                                and not channel.get_busy()):
                            pending_start_sound=None
                            play_start_appearance()
                    channel.set_volume(0 if muted else 1)
                elif channel:
                    if 'death' in getattr(f,'events',[]):channel.play(sfx['death']);playing='death'
                    elif getattr(f,'death',0):pass
                    elif getattr(f,'respawn_wait',0):
                        if playing:channel.stop();playing=''
                    elif 'smart_bomb' in getattr(f,'events',[]):channel.play(sfx['smart_bomb']);playing='smart_bomb'
                    elif playing=='smart_bomb' and channel.get_busy():pass
                    elif 'hyper_start' in getattr(f,'events',[]):channel.stop();playing=''
                    elif 0<getattr(f,'hyper_age',0)<=15:pass
                    elif 'terrain_end' in getattr(f,'events',[]):channel.play(sfx['terrain_end']);playing='terrain'
                    elif 'terrain_flash' in getattr(f,'events',[]):channel.play(sfx['terrain']);playing='terrain'
                    elif playing=='terrain' and channel.get_busy():pass
                    elif 'appear' in getattr(f,'events',[]) and playing not in ('laser','death'):channel.play(sfx['appear']);playing='appear'
                    elif playing=='appear' and channel.get_busy():pass
                    elif controls['fire'] and not old and len(f.lasers):channel.play(sfx['laser']);playing='laser'
                    elif playing in ('laser','death') and channel.get_busy():pass
                    elif controls['thrust'] and not getattr(f,'hyper_age',0) and not getattr(f,'bonus_age',0):
                        if playing!='thrust' or not channel.get_busy():channel.play(sfx['thrust'],loops=-1);playing='thrust'
                    else:
                        if playing:channel.stop();playing=''
                    channel.set_volume(0 if muted else 1)
                if writer:writer.writerow([f.tick,f.bgl,f.plax16,f.plaxv,f.play16,f.playv,f.plabx,f.direction,f.bgdelt])
                if capture and not capture.closed:
                    bottom=b''.join(frame[y*W*3:(y+1)*W*3] for y in reversed(range(H)))
                    capture.frame(rgb_to_bgr(bottom),channel)
                    if args.avi_frames and capture.frames>=args.avi_frames:capture.close()
            win=presentation.present(frame)
            if debug:win.blit(font.render(f'{f.tick}  BGL={f.bgl:04X}  v={f.velocity:.2f}  world={f.world_x:.1f}  screen={f.screen_x}',True,(255,255,255)),(6,6))
            if lab and lab.open:lab.draw(pg,win)
            pg.display.flip()
    finally:
        if capture:capture.close()
        if tr:tr.close()
        pg.quit()
if __name__=='__main__':main()
