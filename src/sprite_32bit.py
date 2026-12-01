"""Traditional 32-Bit Arcade Sprite Processor, Zero-Bounce Crisp Frame Engine & 72-Angle Move Bank.

v22 Razor-Sharp Zero-Bounce + 16-Frame Locomotion Sheet Auto-Discovery:
  - 100% RAZOR-SHARP PIXEL ART: ZERO blurry RGB pixel-morphing or horizontal limb smearing!
    Every single frame is a crisp, unblended 32-bit arcade sprite with 5-bit/channel color
    quantization and a fresh 1px dark arcade outline.
  - ZERO LOCOMOTION BOUNCE: All standing idle, walk, and run frames are strictly locked to
    exact pixel height (h32) and pelvis/waist-centered horizontally (0px head bounce, 0px shimmy).
  - AUTO-DISCOVERY FOR DEDICATED 4x4 (16-FRAME) SHEETS:
      * assets/<id>_loco16.png  (or <sheet_stem>_loco16.png): 8 crisp Walk frames + 8 crisp Run frames!
      * assets/<id>_combat16.png (or <sheet_stem>_combat16.png): 6 Punch + 6 Kick + 4 Stomp frames!
      * assets/<id>_fluid.png & assets/<id>_neutral_moves.png
  - Full 72-compass-angle (5-degree steps: 0, 5, ..., 355) airborne/throw rotation bank +
    19-step Suplex bridge (5..90 deg) + 15-frame continuous planted-boot grapple Tug-of-War.
  - 2D multi-row shelf-packed per-wrestler PNG atlases (max 2048px wide) + C-speed LUT quantization!
"""

from __future__ import annotations

import json
import math
import os
import pygame

from sprite_loader import _compute_foot_anchor_x, _key_out_chroma_green_global

CACHE_VERSION = 26
COMPASS_72 = tuple(range(0, 360, 5))
COMPASS_36 = tuple(range(0, 360, 10))
COMPASS_24 = tuple(range(0, 360, 15))
COMPASS_12 = (0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330)

# C-speed 256-byte LUTs for 5-bit/channel quantization + hard arcade alpha threshold
_Q5_TABLE = bytes(min(255, (i + 4) & 0xF8) for i in range(256))
_ALPHA_TABLE = bytes(0 if i < 115 else 255 for i in range(256))

# Exact 15-pose mapping for dedicated assets/<id>_neutral_moves.png sheets
NEUTRAL_SHEET_KEYS = (
    ("scoop_crouch", "cradle_lift", "overhead_hold", "slam_drive", "whip_hurl"),
    ("facelock", "suplex_hold", "suplex_bridge", "backdrop_duck", "whip_pull"),
    ("vic_cradled", "vic_overhead_flat", "vic_facelocked", "vic_suplex_vert", "vic_mat_bounce"),
)

# Exact 4x4 (16-frame) mapping for dedicated assets/<id>_grapple16.png sheets
GRAPPLE16_SHEET_KEYS = (
    ("grapple_reach", "grapple_lock", "grapple_drive", "grapple_resist"),
    ("grapple_hold_dom", "grapple_headlock_vic", "clinch_knee", "grapple_waistlock"),
    ("scoop_crouch", "overhead_hold", "suplex_hold", "suplex_bridge"),
    ("piledriver_sit", "whip_hurl", "vic_cradled", "vic_mat_bounce"),
)

# Exact 4x4 (16-frame) mapping for dedicated assets/<id>_aerial_ground16.png sheets
AERIAL_GROUND16_SHEET_KEYS = (
    ("elbow_jump", "elbow_dive", "elbow_impact", "knee_drop_tuck"),
    ("top_rope_ready", "dive_launch", "dive_apex", "dive_drop"),
    ("dropkick", "knee_drop_land", "roll_tuck", "roll_belly"),
    ("pin_cover", "hair_pull_reach", "climb_l", "climb_belt_reach"),
)

# Exact 4x4 (16-frame) mapping for dedicated assets/<id>_throws16.png sheets (remaining RR standard throws & fouls)
THROWS16_SHEET_KEYS = (
    ("headbutt_cock", "headbutt_smash", "eye_rake_wind", "eye_rake_swipe"),
    ("choke_grab", "choke_wrench", "vic_blinded", "vic_choked"),
    ("atomic_scoop", "atomic_hoist", "atomic_knee_spike", "vic_tailbone_hop"),
    ("hiptoss_pivot", "hiptoss_hurl", "backdrop_duck", "backdrop_launch"),
)

# Exact 4x4 (16-frame) mapping for dedicated assets/<id>_sell_taunt16.png sheets (selling, recovery & victory!)
SELL_TAUNT16_SHEET_KEYS = (
    ("hit_snap", "hit_stagger", "gut_fold", "gut_clutch"),
    ("dizzy_sway_l", "dizzy_sway_r", "corner_stun", "rope_brace"),
    ("getup_elbow", "getup_knee", "getup_push", "getup_rise"),
    ("taunt_prep", "taunt_peak", "celebrate_arms", "celebrate_belt"),
)

# Exact 4x4 (16-frame) mapping for dedicated assets/<id>_finisher16.png sheets (signature per-legend finishers!)
FINISHER16_SHEET_KEYS = (
    ("fin_00", "fin_01", "fin_02", "fin_03"),
    ("fin_04", "fin_05", "fin_06", "fin_07"),
    ("fin_08", "fin_09", "fin_10", "fin_11"),
    ("fin_12", "fin_13", "fin_14", "fin_15"),
)

# Exact 3x6 (18-frame) additive mapping for assets/<id>_front_grapple_v2.png (Body Slam / Backbreaker / DDT / Irish Whip!)
FRONT_GRAPPLE_V2_SHEET_KEYS = (
    ("fg_scoop_lift", "fg_cradle_hold", "fg_slam_release", "fg_vic_bs_descend", "fg_whip_wrist", "fg_vic_whip_turn"),
    ("fg_bb_lunge", "fg_bb_knee_ready", "fg_bb_knee_impact", "fg_bb_release", "fg_vic_bb_arch", "fg_vic_bb_rolloff"),
    ("fg_ddt_lean", "fg_ddt_fall", "fg_ddt_land", "fg_vic_ddt_pitch", "fg_vic_ddt_spike", "fg_vic_ddt_prone_roll"),
)
FG_V2_CACHE_VERSION = 2

# Exact 6x7 (42-frame) additive mapping for assets/<id>_medium_grapple_v2.png (Vertical Suplex / Piledriver / Headbutt!)
MEDIUM_GRAPPLE_V2_SHEET_KEYS = (
    ("mg_sup_crouch", "mg_sup_lift_mid", "mg_sup_apex", "mg_sup_fall_1", "mg_sup_fall_2", "mg_sup_fall_3", "mg_sup_impact"),
    ("mg_sup_roll", "mg_vic_sup_toeoff", "mg_vic_sup_diag_up", "mg_vic_sup_near_inv", "mg_vic_sup_inverted", "mg_vic_sup_desc_1", "mg_vic_sup_desc_2"),
    ("mg_vic_sup_desc_3", "mg_pd_wide_crouch", "mg_pd_lift_mid", "mg_pd_apex_hold", "mg_pd_drop_1", "mg_pd_drop_2", "mg_pd_drop_3"),
    ("mg_pd_sit_impact", "mg_pd_sit_release", "mg_pd_turn_hand", "mg_vic_pd_folded", "mg_vic_pd_toeoff", "mg_vic_pd_diag_inv", "mg_vic_pd_inverted"),
    ("mg_vic_pd_drop", "mg_vic_pd_impact", "mg_vic_pd_tip_away", "mg_vic_pd_roll_out", "mg_vic_pd_back_roll", "mg_hb_grip", "mg_hb_cock"),
    ("mg_hb_lunge", "mg_hb_contact", "mg_hb_recoil", "mg_vic_hb_held", "mg_vic_hb_impact", "mg_vic_hb_stagger_1", "mg_vic_hb_stagger_2"),
)
MG_V2_CACHE_VERSION = 2

# Exact 6x7 (42-frame) additive mapping for assets/<id>_high_grapple_v2.png (Powerbomb / Spinebuster / Swinging Neckbreaker!)
HIGH_GRAPPLE_V2_SHEET_KEYS = (
    ("hg_pb_prep", "hg_pb_crouch_deep", "hg_pb_lift_rise", "hg_pb_hoist_hi", "hg_pb_apex_stand", "hg_pb_drive_1", "hg_pb_drive_2"),
    ("hg_pb_release", "hg_pb_impact_recoil", "hg_vic_pb_curl", "hg_vic_pb_inv_lift", "hg_vic_pb_rot_up", "hg_vic_pb_seated_apex", "hg_vic_pb_tilt_back"),
    ("hg_vic_pb_desc_1", "hg_vic_pb_desc_2", "hg_vic_pb_pre_imp", "hg_vic_pb_impact", "hg_sb_squat", "hg_sb_carry", "hg_sb_pivot_1"),
    ("hg_sb_turn_34", "hg_sb_drive_low", "hg_sb_impact_low", "hg_sb_withdraw", "hg_vic_sb_air", "hg_vic_sb_turn_1", "hg_vic_sb_turn_2"),
    ("hg_vic_sb_desc", "hg_vic_sb_pre_imp", "hg_vic_sb_impact", "hg_nb_hold", "hg_nb_pivot", "hg_nb_swing_turn", "hg_nb_fall_diag"),
    ("hg_nb_land_side", "hg_nb_roll_recover", "hg_vic_nb_turn_1", "hg_vic_nb_turn_2", "hg_vic_nb_fall_diag", "hg_vic_nb_pre_imp", "hg_vic_nb_impact"),
)
HG_V2_CACHE_VERSION = 1

# Exact 6x8 (48-frame) additive mapping for assets/<id>_critical_grapple_v2.png (Razor's Edge / Spear / F5!)
CRITICAL_GRAPPLE_V2_SHEET_KEYS = (
    ("cg_re_prep", "cg_re_crouch_deep", "cg_re_lift_rise", "cg_re_hoist_hi",
     "cg_re_crucifix_hold", "cg_re_crucifix_flex", "cg_re_release_drive", "cg_re_impact_recoil"),
    ("cg_vic_re_fold", "cg_vic_re_inv_lift", "cg_vic_re_rot_up", "cg_vic_re_arms_open",
     "cg_vic_re_crucifix_hold", "cg_vic_re_crucifix_settle", "cg_vic_re_tilt_release", "cg_vic_re_desc_1"),
    ("cg_vic_re_pre_imp", "cg_vic_re_impact",
     "cg_sp_crouch", "cg_sp_coil", "cg_sp_burst_1", "cg_sp_contact_drive", "cg_sp_fall_horiz", "cg_sp_impact_low"),
    ("cg_sp_kneel_sep",
     "cg_vic_sp_exposed", "cg_vic_sp_react", "cg_vic_sp_fold_back", "cg_vic_sp_lifted",
     "cg_vic_sp_air_back", "cg_vic_sp_pre_imp", "cg_vic_sp_impact"),
    ("cg_f5_prep_low", "cg_f5_lift_mid", "cg_f5_carry_hold", "cg_f5_carry_settle",
     "cg_f5_pivot_turn", "cg_f5_spin_release", "cg_f5_impact_low", "cg_vic_f5_fold"),
    ("cg_vic_f5_lift_diag", "cg_vic_f5_carry_horiz", "cg_vic_f5_spin_1", "cg_vic_f5_release_diag",
     "cg_vic_f5_desc_1", "cg_vic_f5_pre_imp", "cg_vic_f5_impact", "cg_vic_f5_prone"),
)
CG_V2_CACHE_VERSION = 1

# Exact 6x8 (48-cell: 44 active + 4 reserved) additive mapping for assets/<id>_pack01_basics_v2.png
# Pack 01 — Bread-and-Butter Basics: Knife-Edge Chop, Running Lariat, Snapmare, Arm Drag, Hip Toss v2!
PACK01_BASICS_V2_SHEET_KEYS = (
    ("chop_windup", "chop_swing", "chop_contact", "chop_follow",
     "vic_chest_recoil", "vic_chest_clutch", "chop_corner_pin", "vic_corner_recoil"),
    ("lariat_prep", "lariat_extend", "lariat_follow", "lariat_brake",
     "vic_lariat_whip", "vic_lariat_flip", "lariat_heavy_drive", "vic_lariat_spin"),
    ("snapmare_grab", "snapmare_turn", "snapmare_pull", "snapmare_kneel",
     "vic_snap_lean", "vic_snap_invert", "vic_snap_seat", "snapmare_ready"),
    ("armdrag_catch", "armdrag_drop", "armdrag_pull", "armdrag_sit",
     "vic_armdrag_lift", "vic_armdrag_arc", "vic_armdrag_roll", "armdrag_kipup"),
    ("hiptoss_enter", "hiptoss_load", "hiptoss_hurl", "hiptoss_follow",
     "hiptoss_reset", "hiptoss_taunt_wrist", "pad_r4c6", "pad_r4c7"),
    ("vic_hiptoss_load", "vic_hiptoss_apex", "vic_hiptoss_drop", "vic_hiptoss_impact",
     "vic_hiptoss_slide", "vic_hiptoss_groan", "pad_r5c6", "pad_r5c7"),
)
PACK01_RESERVED_KEYS: frozenset[str] = frozenset({"pad_r4c6", "pad_r4c7", "pad_r5c6", "pad_r5c7"})
PACK01_ACTIVE_KEYS: tuple[str, ...] = tuple(
    k for row in PACK01_BASICS_V2_SHEET_KEYS for k in row if k not in PACK01_RESERVED_KEYS
)
PACK01_V2_CACHE_VERSION = 1

# Exact 6x8 (48-cell: 44 active + 4 reserved) additive mapping for assets/<id>_pack02_running_v2.png
# Pack 02 — Running, Rebound & Counter Attacks: Big Boot, Flying Dropkick v2, Shoulder Block, Running Bulldog, Lou Thesz Press!
PACK02_RUNNING_V2_SHEET_KEYS = (
    ("bigboot_chamber", "bigboot_extend", "bigboot_hold", "bigboot_land",
     "vic_boot_jaw", "vic_boot_flyback", "shblock_tuck", "shblock_drive"),
    ("shblock_brake", "vic_chest_impact", "vic_armor_recoil", "dk_launch",
     "dk_extend_1", "dk_extend_2", "dk_land_back", "dk_roll_up"),
    ("vic_chest_blast", "bdog_grab", "bdog_run_1", "bdog_run_2",
     "bdog_leap", "bdog_sit_impact", "vic_bdog_bend", "vic_bdog_drag"),
    ("vic_bdog_air", "vic_bdog_faceplant", "thesz_leap", "thesz_mount",
     "thesz_punch_l", "thesz_punch_r", "vic_thesz_caught", "vic_thesz_pinned"),
    ("vic_thesz_hit_l", "vic_thesz_hit_r", "bigboot_chamber_alt", "dk_apex_hold",
     "shblock_rebound_stagger", "bdog_headlock_clinch", "thesz_mount_posture", "thesz_popup_fist"),
    ("vic_boot_stumble", "vic_dk_crumple", "vic_bdog_skid", "vic_thesz_cover",
     "p02_pad_r5c4", "p02_pad_r5c5", "p02_pad_r5c6", "p02_pad_r5c7"),
)
PACK02_RESERVED_KEYS: frozenset[str] = frozenset({"p02_pad_r5c4", "p02_pad_r5c5", "p02_pad_r5c6", "p02_pad_r5c7"})
PACK02_ACTIVE_KEYS: tuple[str, ...] = tuple(
    k for row in PACK02_RUNNING_V2_SHEET_KEYS for k in row if k not in PACK02_RESERVED_KEYS
)
PACK02_V2_CACHE_VERSION = 1

# Exact 6x8 (48-cell: 44 active + 4 reserved) additive mapping for assets/<id>_pack03_grapples_v2.png
# Pack 03 — Core Classic Grapples & Slams: Scoop Powerslam, Sidewalk Slam, Samoan Drop, Snap Suplex, Atomic Drop v2!
PACK03_GRAPPLES_V2_SHEET_KEYS = (
    ("pslam_catch", "pslam_scoop_low", "pslam_shoulder_carry", "pslam_pivot_turn",
     "pslam_drive_slam", "vic_pslam_tuck", "vic_pslam_perched", "vic_pslam_whip_arc"),
    ("vic_pslam_mat_crush", "swslam_waist_hook", "swslam_side_hoist", "swslam_apex_hold",
     "swslam_sitout_drop", "vic_swslam_tucked", "vic_swslam_horiz", "vic_swslam_impact"),
    ("samoan_fireman_load", "samoan_carry_stand", "samoan_leap_back", "samoan_bridge_land",
     "vic_samoan_drape", "vic_samoan_air_arch", "vic_samoan_flatten", "snapsup_front_lock"),
    ("snapsup_whip_lift", "snapsup_fast_arch", "snapsup_land_back", "vic_snapsup_shoot",
     "vic_snapsup_whip_apex", "vic_snapsup_slam", "atom_rear_waist", "atom_hoist_up"),
    ("atom_knee_cock", "atom_knee_spike", "atom_shove_off", "vic_atom_hoisted",
     "vic_atom_tailbone_hit", "vic_atom_hop_clutch", "pslam_strain_hold", "swslam_pivot_step"),
    ("samoan_step_set", "snapsup_sit_recovery", "atom_rear_cinch", "vic_atom_stumble_fwd",
     "p03_pad_r5c4", "p03_pad_r5c5", "p03_pad_r5c6", "p03_pad_r5c7"),
)
PACK03_RESERVED_KEYS: frozenset[str] = frozenset({"p03_pad_r5c4", "p03_pad_r5c5", "p03_pad_r5c6", "p03_pad_r5c7"})
PACK03_ACTIVE_KEYS: tuple[str, ...] = tuple(
    k for row in PACK03_GRAPPLES_V2_SHEET_KEYS for k in row if k not in PACK03_RESERVED_KEYS
)
PACK03_V2_CACHE_VERSION = 1

# Exact 6x8 (48-cell: 44 active + 4 reserved) additive mapping for assets/<id>_pack04_rear_v2.png
# Pack 04 — Rear Waistlock & Technical Suplexes: German Suplex, Belly-to-Belly Suplex, Back Drop v2, Russian Leg Sweep, Full Nelson Slam!
PACK04_REAR_V2_SHEET_KEYS = (
    ("germ_waistlock", "germ_arch_1", "germ_arch_2", "germ_bridge",
     "germ_release", "vic_germ_trapped", "vic_germ_air_1", "vic_germ_inv"),
    ("vic_germ_spike", "b2b_clasp", "b2b_arch", "b2b_release",
     "b2b_land", "vic_b2b_hugged", "vic_b2b_launch", "vic_b2b_flip"),
    ("vic_b2b_impact", "bdrop_duck", "bdrop_hoist", "bdrop_fall",
     "bdrop_impact", "vic_bdrop_lock", "vic_bdrop_high", "vic_bdrop_desc"),
    ("vic_bdrop_impact", "rls_hook", "rls_sweep", "rls_land",
     "vic_rls_hooked", "vic_rls_fall", "vic_rls_impact", "fn_lock"),
    ("fn_lift", "fn_whip", "fn_release", "vic_fn_trapped",
     "vic_fn_dangling", "vic_fn_desc", "vic_fn_impact", "germ_bridge_hold"),
    ("b2b_catch_brace", "bdrop_hip_set", "rls_leg_trip", "fn_shake_strain",
     "p04_pad_r5c4", "p04_pad_r5c5", "p04_pad_r5c6", "p04_pad_r5c7"),
)
PACK04_RESERVED_KEYS: frozenset[str] = frozenset({"p04_pad_r5c4", "p04_pad_r5c5", "p04_pad_r5c6", "p04_pad_r5c7"})
PACK04_ACTIVE_KEYS: tuple[str, ...] = tuple(
    k for row in PACK04_REAR_V2_SHEET_KEYS for k in row if k not in PACK04_RESERVED_KEYS
)
PACK04_V2_CACHE_VERSION = 1

# Exact 6x8 (48-cell: 44 active + 4 reserved) additive mapping for assets/<id>_pack05_ground_v2.png
# Pack 05 — Ground Attacks & Classic Submissions: Leg Drop, Fist Drop, Boston Crab, Camel Clutch, Abdominal Stretch!
PACK05_GROUND_V2_SHEET_KEYS = (
    ("legdrop_jump", "legdrop_apex", "legdrop_land", "fdrop_windup",
     "fdrop_leap", "fdrop_impact", "crab_grab", "crab_stepover"),
    ("crab_sit_1", "crab_sit_2", "vic_crab_turn", "vic_crab_prone",
     "vic_crab_arch_1", "vic_crab_arch_2", "vic_crab_crawl", "clutch_mount"),
    ("clutch_lock", "clutch_pull_1", "clutch_pull_2", "vic_clutch_lift",
     "vic_clutch_strain_1", "vic_clutch_strain_2", "ab_enter", "ab_lock"),
    ("ab_wrench", "ab_rope_cheat", "vic_ab_caught", "vic_ab_stretch",
     "vic_ab_strain_1", "vic_ab_strain_2", "legdrop_run_hop", "legdrop_sit_bounce"),
    ("fdrop_taunt_shake", "fdrop_kneel_follow", "crab_ankle_cinch", "vic_crab_rope_reach",
     "clutch_thigh_hook", "vic_clutch_escape_surge", "ab_grapevine_set", "vic_ab_hip_counter"),
    ("crab_single_leg_var", "clutch_knee_brace", "ab_ref_glance", "vic_ab_rope_pull",
     "p05_pad_r5c4", "p05_pad_r5c5", "p05_pad_r5c6", "p05_pad_r5c7"),
)
PACK05_RESERVED_KEYS: frozenset[str] = frozenset({"p05_pad_r5c4", "p05_pad_r5c5", "p05_pad_r5c6", "p05_pad_r5c7"})
PACK05_ACTIVE_KEYS: tuple[str, ...] = tuple(
    k for row in PACK05_GROUND_V2_SHEET_KEYS for k in row if k not in PACK05_RESERVED_KEYS
)
PACK05_V2_CACHE_VERSION = 1

# Exact 6x8 (48-cell: 44 active + 4 reserved) additive mapping for assets/<id>_pack06_aerial_v2.png
# Pack 06 — Corner Turnbuckle & Top-Rope High-Flying: Corner 10-Punch, Stinger Splash/Avalanche, Superplex, Flying Crossbody, Frog Splash!
PACK06_AERIAL_V2_SHEET_KEYS = (
    ("c10_climb", "c10_wind", "c10_punch", "c10_hop_off",
     "vic_c10_hit_1", "vic_c10_hit_2", "csplash_leap", "csplash_impact"),
    ("csplash_land", "vic_csplash_squash", "cavalanche_charge", "cavalanche_crush",
     "splex_hoist", "splex_lock_top", "splex_arc_1", "splex_arc_2"),
    ("splex_impact", "vic_splex_perch", "vic_splex_lock_top", "vic_splex_inv_1",
     "vic_splex_inv_2", "vic_splex_impact", "xbody_launch", "xbody_soar"),
    ("xbody_impact", "vic_brace", "vic_xbody_caught", "frog_launch",
     "frog_tuck", "frog_extend", "frog_impact", "frog_bounce"),
    ("c10_punch_alt", "c10_fist_pump", "vic_c10_slump", "vic_csplash_rebound",
     "splex_step_up", "vic_splex_dazed_top", "xbody_roll_cover", "vic_xbody_flatten"),
    ("frog_apex_spread", "frog_rib_clutch", "vic_frog_flattened", "csplash_backpedal",
     "p06_pad_r5c4", "p06_pad_r5c5", "p06_pad_r5c6", "p06_pad_r5c7"),
)
PACK06_RESERVED_KEYS: frozenset[str] = frozenset({"p06_pad_r5c4", "p06_pad_r5c5", "p06_pad_r5c6", "p06_pad_r5c7"})
PACK06_ACTIVE_KEYS: tuple[str, ...] = tuple(
    k for row in PACK06_AERIAL_V2_SHEET_KEYS for k in row if k not in PACK06_RESERVED_KEYS
)
PACK06_V2_CACHE_VERSION = 1

# Exact 6x8 (48-cell: 44 active + 4 reserved) additive mapping for assets/<id>_pack07_heel_tag_v2.png
# Pack 07 — Heel Dirty Tactics & Tag Team Double Teams: Low Blow, Eye Rake v2, Hair-Pull Mat Slam, Double Clothesline, Hart Attack!
PACK07_HEEL_TAG_V2_SHEET_KEYS = (
    ("lblow_drop", "lblow_strike", "lblow_smirk", "vic_lblow_jolt",
     "vic_lblow_kneel", "erake_wind", "erake_swipe", "erake_laugh"),
    ("vic_erake_flinch", "vic_blinded_1", "vic_blinded_2", "hairslam_grab",
     "hairslam_whip", "hairslam_finish", "vic_hair_yank", "vic_hair_arc"),
    ("dt_sync_prep", "dt_twin_lariat", "dt_step_back", "vic_dt_trapped",
     "hart_bearhug", "hart_fly_lariat", "hart_hit", "hart_release"),
    ("vic_hart_held", "vic_hart_whip_flip", "lblow_mule_kick", "lblow_dust_hands",
     "vic_lblow_crumple", "erake_thumb_jab", "vic_blinded_grope", "hairslam_back_rake"),
    ("hairslam_strut", "vic_hair_mat_slap", "dt_apron_reach", "dt_double_flex",
     "vic_dt_launch", "hart_bearhug_lift", "hart_lariat_wind", "hart_cover_ready"),
    ("hart_partner_exit", "vic_hart_neck_snap", "erake_ref_plead", "lblow_ref_peek",
     "p07_pad_r5c4", "p07_pad_r5c5", "p07_pad_r5c6", "p07_pad_r5c7"),
)
PACK07_RESERVED_KEYS: frozenset[str] = frozenset({"p07_pad_r5c4", "p07_pad_r5c5", "p07_pad_r5c6", "p07_pad_r5c7"})
PACK07_ACTIVE_KEYS: tuple[str, ...] = tuple(
    k for row in PACK07_HEEL_TAG_V2_SHEET_KEYS for k in row if k not in PACK07_RESERVED_KEYS
)
PACK07_V2_CACHE_VERSION = 1

# Exact 6x8 (48-cell: 44 active + 4 reserved) additive mapping for assets/<id>_pack08_finishers_v2.png
# Pack 08 — Flagship Finishers & PPV Spectacles: Chokeslam, Tombstone Piledriver, Stone Cold Stunner v2, Sweet Chin Music v2, Diamond Cutter v2!
PACK08_FINISHERS_V2_SHEET_KEYS = (
    ("cslam_grab", "cslam_glare", "cslam_lift_mid", "cslam_apex",
     "cslam_drive", "cslam_impact", "cslam_stand", "vic_cslam_choked"),
    ("vic_cslam_kick", "vic_cslam_air_1", "vic_cslam_apex", "vic_cslam_desc",
     "vic_cslam_impact", "tomb_scoop", "tomb_invert", "tomb_hold_tall"),
    ("tomb_jump", "tomb_kneel_impact", "tomb_release", "tomb_pin_cross",
     "vic_tomb_flip_1", "vic_tomb_flip_2", "vic_tomb_inverted", "vic_tomb_drop"),
    ("vic_tomb_spike", "vic_tomb_collapse", "stun_kick", "stun_pivot_lock",
     "stun_drop", "stun_sit_impact", "stun_sit_recoil", "vic_gut_fold"),
    ("vic_stun_hooked", "vic_stun_snap", "vic_stun_launch", "vic_stun_flip",
     "scm_stomp_1", "scm_stomp_2", "scm_step_turn", "scm_kick_extend"),
    ("scm_follow", "scm_exhaust_drop", "vic_scm_chin_snap", "vic_scm_limp_air",
     "p08_pad_r5c4", "p08_pad_r5c5", "p08_pad_r5c6", "p08_pad_r5c7"),
)
PACK08_RESERVED_KEYS: frozenset[str] = frozenset({"p08_pad_r5c4", "p08_pad_r5c5", "p08_pad_r5c6", "p08_pad_r5c7"})
PACK08_ACTIVE_KEYS: tuple[str, ...] = tuple(
    k for row in PACK08_FINISHERS_V2_SHEET_KEYS for k in row if k not in PACK08_RESERVED_KEYS
)
PACK08_V2_CACHE_VERSION = 1

PACK08_ANCHORS: dict[str, tuple[int, int]] = {
    "cslam_grab": (26, -54),
    "cslam_glare": (26, -62),
    "cslam_lift_mid": (22, -88),
    "cslam_apex": (20, -104),
    "cslam_drive": (32, -48),
    "cslam_impact": (36, -16),
    "tomb_scoop": (16, -42),
    "tomb_invert": (14, -56),
    "tomb_hold_tall": (12, -52),
    "tomb_jump": (12, -54),
    "tomb_kneel_impact": (12, -24),
    "tomb_pin_cross": (24, -14),
    "stun_kick": (32, -34),
    "stun_pivot_lock": (-10, -48),
    "stun_drop": (-8, -32),
    "stun_sit_impact": (-8, -18),
    "scm_kick_extend": (46, -56),
}


def _key_out_chroma_magenta_global(sheet: pygame.Surface) -> tuple[pygame.Surface, int, int]:
    """Globally remove solid flat #FF00FF pure magenta background while preserving pink/purple ring gear!

    Specifically protects Bret Hart's pink singlet (#E83E98: r-b=80, g=62) and Rick Rude's purple tights
    (g>=60) by requiring tight RGB symmetry (|r-b|<=32), low green (g<=48), and tight distance to sampled
    pure-magenta corners.
    """
    w, h = sheet.get_size()
    rgba = sheet.convert_alpha()
    buf = bytearray(pygame.image.tobytes(rgba, "RGBA"))
    corners = [
        (min(4, max(0, w - 1)), min(4, max(0, h - 1))),
        (max(0, w - 5), min(4, max(0, h - 1))),
        (min(4, max(0, w - 1)), max(0, h - 5)),
        (max(0, w - 5), max(0, h - 5)),
    ]
    bg_r = sum(buf[(y * w + x) * 4] for x, y in corners) // 4
    bg_g = sum(buf[(y * w + x) * 4 + 1] for x, y in corners) // 4
    bg_b = sum(buf[(y * w + x) * 4 + 2] for x, y in corners) // 4

    # Pass 1: Strict global pure-magenta (#FF00FF) keying
    total_px = w * h
    for idx in range(total_px):
        o = idx * 4
        r, g, b = buf[o], buf[o + 1], buf[o + 2]
        if r >= 198 and b >= 198 and g <= 58 and abs(r - b) <= 36:
            dr, dg, db = r - bg_r, g - bg_g, b - bg_b
            if (dr * dr + dg * dg + db * db) <= 58 * 58:
                buf[o + 3] = 0

    # Pass 2: 3-pass outer edge fringe cleanup & magenta outline de-spill (strictly on pixels bordering transparency!)
    # Strips JPEG/anti-aliasing magenta halo (e.g. (165, 14, 165)) without touching Bret Hart pink (#E83E98: r-b=80)
    # or interior purple gear (which sits inside the 1px dark ink outline).
    for _ in range(3):
        to_clear = []
        for y in range(1, h - 1):
            row_off = y * w
            for x in range(1, w - 1):
                idx = row_off + x
                o = idx * 4
                if buf[o + 3] == 0:
                    continue
                if (
                    buf[(idx - 1) * 4 + 3] == 0
                    or buf[(idx + 1) * 4 + 3] == 0
                    or buf[(idx - w) * 4 + 3] == 0
                    or buf[(idx + w) * 4 + 3] == 0
                ):
                    r, g, b = buf[o], buf[o + 1], buf[o + 2]
                    if r > g + 30 and b > g + 30 and abs(r - b) <= 44 and g <= 96:
                        if r >= 122 and b >= 122:
                            to_clear.append(o)
                        else:
                            # Convert remaining dark magenta-tinted outline fringe to clean neutral dark outline
                            neutral = min(28, max(12, g + 4))
                            buf[o] = neutral
                            buf[o + 1] = neutral
                            buf[o + 2] = neutral + 4
        for o in to_clear:
            buf[o + 3] = 0

    # Pass 3: 2-ring perimeter de-spill on dark outline pixels (within 2px of transparency)
    # Neutralizes JPEG 4:2:0 plum/violet outline tint back to crisp dark arcade ink without touching pink/purple gear!
    border_mask = bytearray(total_px)
    for y in range(1, h - 1):
        row_off = y * w
        for x in range(1, w - 1):
            idx = row_off + x
            if buf[idx * 4 + 3] == 0:
                continue
            if (
                buf[(idx - 1) * 4 + 3] == 0
                or buf[(idx + 1) * 4 + 3] == 0
                or buf[(idx - w) * 4 + 3] == 0
                or buf[(idx + w) * 4 + 3] == 0
            ):
                border_mask[idx] = 1
    ring2_mask = bytearray(border_mask)
    for y in range(1, h - 1):
        row_off = y * w
        for x in range(1, w - 1):
            idx = row_off + x
            if border_mask[idx] or buf[idx * 4 + 3] == 0:
                continue
            if border_mask[idx - 1] or border_mask[idx + 1] or border_mask[idx - w] or border_mask[idx + w]:
                ring2_mask[idx] = 1

    for idx in range(total_px):
        if not ring2_mask[idx]:
            continue
        o = idx * 4
        r, g, b = buf[o], buf[o + 1], buf[o + 2]
        if r > g + 16 and b > g + 16 and abs(r - b) <= 44 and g <= 76 and max(r, b) <= 168:
            neutral = min(28, max(12, g))
            buf[o] = neutral
            buf[o + 1] = neutral
            buf[o + 2] = neutral + 4

    return pygame.image.frombytes(bytes(buf), (w, h), "RGBA"), w, h


def _quantize_32bit_arcade(surf: pygame.Surface) -> pygame.Surface:
    """Apply crisp PS1/Saturn/CPS-2 32-bit 5-bit/channel quantization + 1px dark arcade pixel outline."""
    w, h = surf.get_size()
    rgba = surf.convert_alpha()
    raw = pygame.image.tobytes(rgba, "RGBA")
    buf = bytearray(raw.translate(_Q5_TABLE))
    buf[3::4] = raw[3::4].translate(_ALPHA_TABLE)

    quant = pygame.image.frombytes(bytes(buf), (w, h), "RGBA")
    out = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
    mask = pygame.mask.from_surface(quant, 128)
    outline_s = mask.to_surface(setcolor=(16, 14, 22, 255), unsetcolor=(0, 0, 0, 0))
    out.blit(outline_s, (0, 1))
    out.blit(outline_s, (2, 1))
    out.blit(outline_s, (1, 0))
    out.blit(outline_s, (1, 2))
    out.blit(quant, (1, 1))
    return out


def _compute_waist_anchor_x(surf: pygame.Surface) -> int:
    """Horizontal center-of-mass across the pelvis/waist band (46%..62% height) — immune to swinging limbs!"""
    w, h = surf.get_size()
    if w <= 2 or h <= 2:
        return w // 2
    y0 = max(0, int(h * 0.46))
    y1 = min(h, max(y0 + 2, int(h * 0.62)))
    buf = pygame.image.tobytes(surf.convert_alpha(), "RGBA")
    xs = 0
    cnt = 0
    for y in range(y0, y1):
        row = y * w * 4
        for x in range(w):
            if buf[row + x * 4 + 3] >= 96:
                xs += x
                cnt += 1
    return (xs // cnt) if cnt > 0 else (w // 2)


def _normalize_exact_height(raw_surf: pygame.Surface, target_h: int) -> pygame.Surface:
    """Scale raw sprite to EXACT target_h (0px vertical height jitter!) preserving aspect ratio."""
    w, h = raw_surf.get_size()
    if h <= 4 or h == target_h:
        return raw_surf.convert_alpha()
    nw = max(4, int(round(w * (target_h / float(h)))))
    return pygame.transform.smoothscale(raw_surf, (nw, target_h)).convert_alpha()


def _make_squashed_32bit(raw_clean: pygame.Surface, sx: float, sy: float) -> tuple[pygame.Surface, int]:
    w, h = raw_clean.get_size()
    nw = max(4, int(round(w * sx)))
    nh = max(4, int(round(h * sy)))
    s = pygame.transform.smoothscale(raw_clean, (nw, nh))
    spr = _quantize_32bit_arcade(s)
    return spr, _compute_foot_anchor_x(spr)


def _make_torso_lean_32bit(
    raw_clean: pygame.Surface,
    lean_px: float,
    crouch_sy: float = 0.92,
    waist_anchor: bool = False,
) -> tuple[pygame.Surface, int]:
    """Bend upper torso forward (+lean_px) or backward (-lean_px) with 0.0px planted-boot horizontal slip!"""
    w, h = raw_clean.get_size()
    nh = max(8, int(round(h * crouch_sy)))
    squashed = pygame.transform.smoothscale(raw_clean, (w, nh)) if nh != h else raw_clean.convert_alpha()
    orig_foot_x = _compute_foot_anchor_x(squashed)
    lean_i = int(round(lean_px))
    pad_l = max(0, -lean_i) + 2
    pad_r = max(0, lean_i) + 2
    canvas = pygame.Surface((w + pad_l + pad_r, nh), pygame.SRCALPHA)
    waist_y = int(nh * 0.62)  # Bottom 38% (knees, shins & boots) stays 100% planted flat on canvas!
    for y in range(nh):
        if y < waist_y and waist_y > 0:
            t = (waist_y - y) / float(waist_y)
            sx = int(round(lean_px * (t ** 1.15)))
        else:
            sx = 0
        canvas.blit(squashed, (pad_l + sx, y), pygame.Rect(0, y, w, 1))
    trim_x = 0
    bbox = canvas.get_bounding_rect(min_alpha=64)
    if bbox.w > 4 and bbox.h > 4:
        trim_x = bbox.x
        out_h = nh if abs(crouch_sy - 1.0) < 0.001 else bbox.h
        out_y = 0 if abs(crouch_sy - 1.0) < 0.001 else bbox.y
        trimmed = pygame.Surface((bbox.w, out_h), pygame.SRCALPHA)
        trimmed.blit(canvas, (0, 0), pygame.Rect(bbox.x, out_y, bbox.w, out_h))
        canvas = trimmed
    spr = _quantize_32bit_arcade(canvas)
    if waist_anchor:
        ax = _compute_waist_anchor_x(spr)
    else:
        # Exact planted-boot X preserved through shear + trim + 1px outline (0.0px boot drift!)
        ax = max(1, min(spr.get_width() - 2, (pad_l + orig_foot_x) - trim_x + 1))
    return spr, ax


def _make_rotated_32bit(raw_clean: pygame.Surface, angle_deg: int, foot_anchor: bool = False) -> tuple[pygame.Surface, int]:
    """Pre-bake a razor-sharp 32-bit pixel-re-outlined rotated frame at an exact compass angle."""
    ang = angle_deg % 360
    if ang == 0:
        spr = _quantize_32bit_arcade(raw_clean)
        return spr, (_compute_foot_anchor_x(spr) if foot_anchor else spr.get_width() // 2)
    if ang == 180:
        flipped = pygame.transform.flip(raw_clean, False, True)
        spr = _quantize_32bit_arcade(flipped)
        return spr, spr.get_width() // 2
    rot = pygame.transform.rotozoom(raw_clean, ang, 1.0)
    spr = _quantize_32bit_arcade(rot)
    return spr, (_compute_foot_anchor_x(spr) if foot_anchor else spr.get_width() // 2)


def _make_climb_32bit(lift_raw: pygame.Surface, side: int) -> tuple[pygame.Surface, int]:
    """Alternating hand-over-hand Steel Cage & Ladder climb pose (head/spine locked, arms/knees alternate rungs!)."""
    w, h = lift_raw.get_size()
    cx = _compute_waist_anchor_x(lift_raw)
    pad = 7
    canvas = pygame.Surface((w, h + pad * 2), pygame.SRCALPHA)
    spine_hw = max(4.0, w * 0.14)
    limb_span = max(6.0, w * 0.24)
    for x in range(w):
        dx = float(x - cx)
        if abs(dx) <= spine_hw:
            dy = 0
        elif dx < 0.0:
            t = min(1.0, (-dx - spine_hw) / limb_span)
            dy = int(round(-side * 5.0 * t))
        else:
            t = min(1.0, (dx - spine_hw) / limb_span)
            dy = int(round(side * 5.0 * t))
        canvas.blit(lift_raw, (x, pad + dy), pygame.Rect(x, 0, 1, h))
    bbox = canvas.get_bounding_rect(min_alpha=64)
    if bbox.w > 4 and bbox.h > 4:
        trimmed = pygame.Surface((bbox.w, bbox.h), pygame.SRCALPHA)
        trimmed.blit(canvas, (0, 0), bbox)
        canvas = trimmed
    spr = _quantize_32bit_arcade(canvas)
    return spr, _compute_waist_anchor_x(spr)


def _make_grapple_arm_wrap_32bit(grapple_pair: tuple[pygame.Surface, int]) -> tuple[pygame.Surface, int]:
    """Genesis $8000 Interleaved Limb Layer: isolates ONLY the outstretched forearm & gripping hand
    past the torso (curved organic cuff, ZERO chest/singlet rectangle seam!) at the exact same (w, h, foot_x)."""
    spr, fx = grapple_pair
    w, h = spr.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    y0 = int(h * 0.33)
    y1 = int(h * 0.57)
    mid_y = h * 0.45
    base_x0 = max(fx + 8, int(w * 0.70))
    for y in range(y0, min(h, y1)):
        x0 = min(w, base_x0 + int(abs(y - mid_y) * 0.65))
        if x0 < w:
            out.blit(spr, (x0, y), pygame.Rect(x0, y, w - x0, 1))
    return out, fx


def _make_depth_walk_32bit(raw_clean: pygame.Surface, target_h: int, away: bool = False) -> tuple[pygame.Surface, int]:
    """Full-width depth-lit stride for vertical (up/down) walking — zero paper-thin horizontal squish!"""
    norm = _normalize_exact_height(raw_clean, target_h)
    turned = norm.copy()
    if away:
        # Subtle cool back-rope shadow tint when stepping away toward the back ropes
        turned.fill((14, 14, 18, 0), special_flags=pygame.BLEND_RGB_SUB)
    spr = _quantize_32bit_arcade(turned)
    return spr, _compute_waist_anchor_x(spr)


def _make_pin_cover_32bit(getup_raw: pygame.Surface) -> tuple[pygame.Surface, int]:
    """Clean, unbroken low flat chest-cover pin (zero spliced limbs, rock-steady cover on top!)."""
    return _make_squashed_32bit(getup_raw, 1.12, 0.70)


def _extract_headshot_32bit(sheet_path: str, preserve_bright_green: bool = False, size: int = 48) -> pygame.Surface:
    """Fast-crop ONLY cell (row=2, col=0) front-facing lift pose -> razor-sharp 32-bit arcade headshot!"""
    raw = pygame.image.load(sheet_path)
    rw, rh = raw.get_size()
    cell_w = max(32, int(rw * 0.24))
    cell_y = int(rh * 0.68)
    cell_h = max(32, rh - cell_y)
    sub = raw.subsurface(pygame.Rect(0, cell_y, cell_w, cell_h))
    if sub.get_height() > 190:
        sc = 180.0 / float(sub.get_height())
        sub = pygame.transform.smoothscale(sub, (max(16, int(round(sub.get_width() * sc))), 180))
    keyed, kw, kh = _key_out_chroma_green_global(sub, strip_grid=False, preserve_bright_green=preserve_bright_green)

    mask = pygame.mask.from_surface(keyed, threshold=128)
    comps = [c for c in mask.get_bounding_rects() if c.w >= 16 and c.h >= 24]
    if comps:
        primary = max(comps, key=lambda r: r.w * r.h)
        fig = pygame.Surface((primary.w, primary.h), pygame.SRCALPHA)
        fig.blit(keyed, (0, 0), primary)
    else:
        fig = keyed

    fw, fh = fig.get_size()
    waist_y = int(fh * 0.48)
    waist_h = max(4, int(fh * 0.16))
    wb = fig.subsurface(pygame.Rect(0, waist_y, fw, min(waist_h, fh - waist_y))).get_bounding_rect(min_alpha=96)
    cx = (wb.x + wb.w // 2) if wb.w > 6 else (fw // 2)
    tw = max(14, wb.w) if wb.w > 6 else int(fw * 0.38)

    hx0 = max(0, cx - max(4, int(tw * 0.20)))
    hx1 = min(fw, cx + max(4, int(tw * 0.20)))
    head_col = fig.subsurface(pygame.Rect(hx0, 0, max(4, hx1 - hx0), fh))
    hb = head_col.get_bounding_rect(min_alpha=128)
    head_top = hb.y if hb.h > 8 else int(fh * 0.10)

    box = max(24, int(round(fh * 0.36)))
    crop_x = max(0, min(fw - box, cx - box // 2))
    crop_y = max(0, min(fh - box, head_top - max(2, int(box * 0.08))))
    actual_w = min(box, fw - crop_x)
    actual_h = min(box, fh - crop_y)
    patch = pygame.Surface((box, box), pygame.SRCALPHA)
    patch.blit(fig, ((box - actual_w) // 2, 0), pygame.Rect(crop_x, crop_y, actual_w, actual_h))

    scaled = pygame.transform.smoothscale(patch, (size, size))
    return _quantize_32bit_arcade(scaled)


def _crop_clean_raw(
    keyed: pygame.Surface,
    rc: pygame.Rect,
    scale: float,
    clamp_height: int | None = None,
) -> pygame.Surface:
    sub = pygame.Surface((rc.w, rc.h), pygame.SRCALPHA)
    sub.blit(keyed, (0, 0), rc)

    mask = pygame.mask.from_surface(sub, threshold=128)
    comps = mask.get_bounding_rects()
    if len(comps) > 1:
        main_rects = [c for c in comps if c.w * c.h >= 240]
        if main_rects:
            union = main_rects[0].copy()
            for c in main_rects[1:]:
                union.union_ip(c)
            cleaned = pygame.Surface((union.w, union.h), pygame.SRCALPHA)
            cleaned.blit(sub, (0, 0), union)
            sub = cleaned

    eff_scale = scale
    if clamp_height is not None and sub.get_height() > 16:
        raw_h = sub.get_height() * scale
        lo, hi = clamp_height * 0.985, clamp_height * 1.015
        if raw_h < lo:
            eff_scale = lo / sub.get_height()
        elif raw_h > hi:
            eff_scale = hi / sub.get_height()

    nw = max(4, int(round(sub.get_width() * eff_scale)))
    nh = max(4, int(round(sub.get_height() * eff_scale)))
    return pygame.transform.smoothscale(sub, (nw, nh))


def _slice_grid_raw(
    sheet_path: str,
    rows_n: int,
    cols_n: int,
    target_h_32: int,
    scale: float | None = None,
    fixed_cells: bool = False,
    strip_grid: bool = False,
    stabilize_rows: tuple[int, ...] = (),
    preserve_bright_green: bool = False,
    chroma_key: str = "green",
    cell_pad: int | None = None,
) -> tuple[list[list[pygame.Surface]], float]:
    """Slice any RxC chroma-keyed sprite sheet (chroma-green legacy OR #FF00FF pure magenta Pack v2!)."""
    raw = pygame.image.load(sheet_path)
    if raw.get_width() > 1600:
        nw = 1408
        nh = max(64, int(round(raw.get_height() * (nw / float(raw.get_width())))))
        raw = pygame.transform.smoothscale(raw, (nw, nh))
    if chroma_key == "magenta":
        keyed, w, h = _key_out_chroma_magenta_global(raw)
    elif chroma_key == "auto_magenta":
        rw, rh = raw.get_size()
        c0 = raw.get_at((min(4, max(0, rw - 1)), min(4, max(0, rh - 1))))
        if c0[1] > c0[0] + 25 and c0[1] > c0[2] + 15:
            keyed, w, h = _key_out_chroma_green_global(raw, strip_grid=strip_grid, preserve_bright_green=preserve_bright_green)
        else:
            keyed, w, h = _key_out_chroma_magenta_global(raw)
    else:
        keyed, w, h = _key_out_chroma_green_global(raw, strip_grid=strip_grid, preserve_bright_green=preserve_bright_green)

    if fixed_cells or (rows_n != 3 or cols_n != 5):
        cw, ch = w / float(cols_n), h / float(rows_n)
        rows: list[list[pygame.Rect]] = []
        for ridx in range(rows_n):
            row_rects: list[pygame.Rect] = []
            y0, y1 = int(round(ridx * ch)), int(round((ridx + 1) * ch))
            for cidx in range(cols_n):
                x0, x1 = int(round(cidx * cw)), int(round((cidx + 1) * cw))
                pad = cell_pad if cell_pad is not None else (6 if strip_grid else 3)
                cell_rect = pygame.Rect(x0 + pad, y0 + pad, max(1, x1 - x0 - pad * 2), max(1, y1 - y0 - pad * 2))
                cell = keyed.subsurface(cell_rect)
                bbox = cell.get_bounding_rect(min_alpha=128)
                if bbox.w > 8 and bbox.h > 8:
                    row_rects.append(pygame.Rect(cell_rect.x + bbox.x, cell_rect.y + bbox.y, bbox.w, bbox.h))
                else:
                    row_rects.append(pygame.Rect(x0, y0, 16, 16))
            rows.append(row_rects)
    else:
        row_bands = [(0, int(h * 0.35)), (int(h * 0.35), int(h * 0.67)), (int(h * 0.67), h)]
        rows = []
        for y0, y1 in row_bands:
            band = keyed.subsurface(pygame.Rect(0, y0, w, y1 - y0))
            mask = pygame.mask.from_surface(band, threshold=128)
            rects = [pygame.Rect(r.x, r.y + y0, r.w, r.h) for r in mask.get_bounding_rects() if r.w >= 24 and r.h >= 24]
            merged: list[pygame.Rect] = []
            for r in sorted(rects, key=lambda rc: rc.w * rc.h, reverse=True):
                expanded = r.inflate(6, 6)
                hit_idx = None
                for i, m in enumerate(merged):
                    if m.colliderect(expanded):
                        hit_idx = i
                        break
                if hit_idx is not None:
                    merged[hit_idx] = merged[hit_idx].union(r)
                else:
                    merged.append(r.copy())
            merged = sorted(merged, key=lambda rc: rc.w * rc.h, reverse=True)[:cols_n]
            merged.sort(key=lambda rc: rc.centerx)
            while len(merged) < cols_n:
                merged.append(merged[-1] if merged else pygame.Rect(0, y0, 16, 16))
            rows.append(merged)

    if scale is None:
        idle_h = rows[0][0].h if rows and rows[0] else 220
        scale = target_h_32 / float(max(16, idle_h))

    grid: list[list[pygame.Surface]] = []
    for ridx in range(rows_n):
        clamp_h = target_h_32 if ridx in stabilize_rows else None
        grid.append([_crop_clean_raw(keyed, rc, scale, clamp_height=clamp_h) for rc in rows[ridx]])
    return grid, scale


def _slice_3x5_raw(
    sheet_path: str,
    target_h_32: int,
    scale: float | None = None,
    fixed_cells: bool = False,
    strip_grid: bool = False,
    stabilize_rows: tuple[int, ...] = (),
    preserve_bright_green: bool = False,
) -> tuple[list[list[pygame.Surface]], float]:
    return _slice_grid_raw(
        sheet_path,
        rows_n=3,
        cols_n=5,
        target_h_32=target_h_32,
        scale=scale,
        fixed_cells=fixed_cells,
        strip_grid=strip_grid,
        stabilize_rows=stabilize_rows,
        preserve_bright_green=preserve_bright_green,
    )


def _finalize(raw_surf: pygame.Surface, waist_anchor: bool = False) -> tuple[pygame.Surface, int]:
    spr = _quantize_32bit_arcade(raw_surf)
    ax = _compute_waist_anchor_x(spr) if waist_anchor else _compute_foot_anchor_x(spr)
    return spr, ax


def _pair_flips(items: list[tuple[pygame.Surface, int]]) -> dict:
    r_list = items
    l_list = [(pygame.transform.flip(s, True, False), s.get_width() - fx) for s, fx in items]
    return {"R": r_list, "L": l_list}


def _sheet_stem(entry: dict) -> str:
    """Turn 'hulk_hogan_firepro.png' -> 'hulk_hogan' for flexible sheet auto-discovery."""
    base = os.path.splitext(entry["sheet"])[0]
    return base[:-8] if base.endswith("_firepro") else base


def _discover_variant_sheet(assets_dir: str, entry: dict, suffix: str) -> str | None:
    """Auto-discover either assets/<id>_<suffix>.png OR assets/<sheet_stem>_<suffix>.png!"""
    for prefix in (entry["id"], _sheet_stem(entry)):
        p = os.path.join(assets_dir, f"{prefix}_{suffix}.png")
        if os.path.exists(p):
            return p
    return None


def _discover_fluid_sheet(assets_dir: str, entry: dict) -> tuple[str | None, bool]:
    if entry.get("fluid_sheet"):
        p = os.path.join(assets_dir, entry["fluid_sheet"])
        if os.path.exists(p):
            return p, bool(entry.get("fluid_strip_grid", False))
    p = _discover_variant_sheet(assets_dir, entry, "fluid")
    return (p, False) if p else (None, False)


def _discover_loco16_sheet(assets_dir: str, entry: dict) -> str | None:
    """Auto-discover dedicated 4x4 16-Frame Locomotion Sheet (8 Walk + 8 Run)!"""
    return _discover_variant_sheet(assets_dir, entry, "loco16")


def _discover_angles16_sheet(assets_dir: str, entry: dict) -> str | None:
    """Auto-discover optional 4x4 Multi-Angle Sheet (4 Front-3/4 + 4 Rear-3/4 + 4 Backpedal + 2 Pivot + 2 Guard)."""
    return _discover_variant_sheet(assets_dir, entry, "angles16")


def _discover_combat16_sheet(assets_dir: str, entry: dict) -> str | None:
    """Auto-discover dedicated 4x4 16-Frame Combat Sheet (6 Punch + 6 Kick + 4 Stomp)!"""
    return _discover_variant_sheet(assets_dir, entry, "combat16")


def _discover_neutral_sheet(assets_dir: str, wid: str) -> str | None:
    p = os.path.join(assets_dir, f"{wid}_neutral_moves.png")
    return p if os.path.exists(p) else None


def _discover_grapple16_sheet(assets_dir: str, entry: dict) -> str | None:
    """Auto-discover dedicated 4x4 16-Frame Grapple & Throw Sheet (assets/<id>_grapple16.png)."""
    return _discover_variant_sheet(assets_dir, entry, "grapple16")


def _discover_aerial_ground16_sheet(assets_dir: str, entry: dict) -> str | None:
    """Auto-discover dedicated 4x4 16-Frame Ground, Aerial & Match-Prop Sheet (assets/<id>_aerial_ground16.png)."""
    return _discover_variant_sheet(assets_dir, entry, "aerial_ground16")


def _discover_throws16_sheet(assets_dir: str, entry: dict) -> str | None:
    """Auto-discover dedicated 4x4 16-Frame Standard Throws & Fouls Sheet (assets/<id>_throws16.png)."""
    return _discover_variant_sheet(assets_dir, entry, "throws16")


def _discover_sell_taunt16_sheet(assets_dir: str, entry: dict) -> str | None:
    """Auto-discover dedicated 4x4 16-Frame Selling, Recovery & Taunt Sheet (assets/<id>_sell_taunt16.png)."""
    return _discover_variant_sheet(assets_dir, entry, "sell_taunt16")


def _discover_finisher16_sheet(assets_dir: str, entry: dict) -> str | None:
    """Auto-discover dedicated 4x4 16-Frame Signature Finisher Sheet (assets/<id>_finisher16.png)."""
    return _discover_variant_sheet(assets_dir, entry, "finisher16")


def _dump_single_atlas(cache_dir: str, atlas_name: str, adict: dict, max_w: int = 2048) -> dict:
    """2D multi-row shelf-packed PNG atlas (handles 1000+ crisp 32-bit sprites cleanly & fast!)."""
    os.makedirs(cache_dir, exist_ok=True)
    frames_flat: list[tuple[str, pygame.Surface, int]] = []
    for anim_key, fl in adict.items():
        for surf, fx in fl["R"]:
            frames_flat.append((anim_key, surf, int(fx)))

    placements: list[tuple[str, pygame.Surface, int, int, int]] = []
    x_cur = 1
    y_cur = 1
    row_h = 0
    used_w = 4
    for anim_key, surf, fx in frames_flat:
        sw, sh = surf.get_size()
        if x_cur > 1 and x_cur + sw + 2 > max_w:
            x_cur = 1
            y_cur += row_h + 2
            row_h = 0
        placements.append((anim_key, surf, fx, x_cur, y_cur))
        x_cur += sw + 2
        if x_cur > used_w:
            used_w = x_cur
        if sh > row_h:
            row_h = sh
    total_h = max(4, y_cur + row_h + 2)

    atlas = pygame.Surface((used_w, total_h), pygame.SRCALPHA)
    rects_meta: dict[str, list] = {}
    for anim_key, surf, fx, px, py in placements:
        sw, sh = surf.get_size()
        atlas.blit(surf, (px, py))
        rects_meta.setdefault(anim_key, []).append([px, py, sw, sh, fx])
    pygame.image.save(atlas, os.path.join(cache_dir, atlas_name))
    return {"atlas": atlas_name, "anims": rects_meta}


def _load_single_atlas(cache_dir: str, entry: dict) -> dict:
    atlas = pygame.image.load(os.path.join(cache_dir, entry["atlas"])).convert_alpha()
    out = {}
    for anim_key, rects in entry["anims"].items():
        items = []
        for x, y, w, h, fx in rects:
            items.append((atlas.subsurface(pygame.Rect(x, y, w, h)), int(fx)))
        out[anim_key] = _pair_flips(items)
    return out


def _wrestler_sig(assets_dir: str, entry: dict) -> dict:
    sig: dict[str, float | int] = {"v": CACHE_VERSION}
    files = [entry["sheet"]]
    fp, _ = _discover_fluid_sheet(assets_dir, entry)
    if fp:
        files.append(os.path.basename(fp))
    for extra in (
        _discover_loco16_sheet(assets_dir, entry),
        _discover_angles16_sheet(assets_dir, entry),
        _discover_combat16_sheet(assets_dir, entry),
        _discover_grapple16_sheet(assets_dir, entry),
        _discover_aerial_ground16_sheet(assets_dir, entry),
        _discover_throws16_sheet(assets_dir, entry),
        _discover_sell_taunt16_sheet(assets_dir, entry),
        _discover_finisher16_sheet(assets_dir, entry),
        _discover_variant_sheet(assets_dir, entry, "boxer_extras"),
        _discover_neutral_sheet(assets_dir, entry["id"]),
    ):
        if extra:
            files.append(os.path.basename(extra))
    for fn in files:
        p = os.path.join(assets_dir, fn)
        if os.path.exists(p):
            sig[fn] = round(os.path.getmtime(p), 2)
    return sig


def load_32bit_portraits(assets_dir: str) -> dict[str, pygame.Surface]:
    """Ultra-fast (<0.05s cached!) 24-Legend 32-bit arcade headshot loader for the Select Screen."""
    from roster import ROSTER as _ACTIVE, SELECT_ROSTER
    ROSTER = list(_ACTIVE) + [r for r in SELECT_ROSTER if r not in _ACTIVE]

    cache_dir = os.path.join(assets_dir, "cache_32bit")
    sig: dict[str, float | int] = {"pv": 3}
    for r in ROSTER:
        p = os.path.join(assets_dir, r["sheet"])
        if os.path.exists(p):
            sig[r["sheet"]] = round(os.path.getmtime(p), 2)

    meta_path = os.path.join(cache_dir, "portraits.json")
    atlas_path = os.path.join(cache_dir, "atlas_portraits.png")
    if os.path.exists(meta_path) and os.path.exists(atlas_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            if meta.get("sig") == sig:
                atlas = pygame.image.load(atlas_path).convert_alpha()
                return {wid: atlas.subsurface(pygame.Rect(*rc)) for wid, rc in meta["rects"].items()}
        except Exception:
            pass

    os.makedirs(cache_dir, exist_ok=True)
    portraits: dict[str, pygame.Surface] = {}
    for entry in ROSTER:
        wid = entry["id"]
        portraits[wid] = _extract_headshot_32bit(
            os.path.join(assets_dir, entry["sheet"]),
            preserve_bright_green=bool(entry.get("preserve_bright_green", False)),
            size=48,
        )

    total_w = sum(s.get_width() + 2 for s in portraits.values()) + 2
    max_h = max((s.get_height() for s in portraits.values()), default=50) + 2
    atlas = pygame.Surface((max(4, total_w), max(4, max_h)), pygame.SRCALPHA)
    rects: dict[str, list[int]] = {}
    x_cur = 1
    for wid, surf in portraits.items():
        sw, sh = surf.get_size()
        atlas.blit(surf, (x_cur, 1))
        rects[wid] = [x_cur, 1, sw, sh]
        x_cur += sw + 2
    pygame.image.save(atlas, atlas_path)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({"sig": sig, "rects": rects}, f)
    return portraits


def _build_single_wrestler(assets_dir: str, entry: dict) -> tuple[dict, float]:
    wid = entry["id"]
    h32 = int(round(entry["height"] * 0.50))
    keep_green = bool(entry.get("preserve_bright_green", False))
    base_path = os.path.join(assets_dir, entry["sheet"])
    b_raw, scale = _slice_3x5_raw(
        base_path,
        target_h_32=h32,
        stabilize_rows=(0, 1),
        preserve_bright_green=keep_green,
    )
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    # Strictly height-normalized crisp standing raw poses (0px vertical bounce, ZERO pixel blending!)
    idle_raw = _normalize_exact_height(b0[0], h32)
    p_wind_raw = _normalize_exact_height(b1[1], h32)
    p_ext_raw = _normalize_exact_height(b1[2], h32)
    k_ext_raw = _normalize_exact_height(b1[3], h32)
    grapple_raw = b2[4] if (wid in ("bret", "owen") and entry.get("grapple_r2c4")) else b1[4]
    lift_raw = b2[0]
    hit_raw = b2[1]
    fall_raw = b2[2]
    down_raw = b2[3]
    kneel_raw = b2[4]

    # Default crisp, unblended base-sheet animations (ZERO blur, ZERO vertical bounce!)
    idle_frames = [
        _finalize(idle_raw, waist_anchor=True),
        _make_torso_lean_32bit(idle_raw, lean_px=1.0, crouch_sy=1.0, waist_anchor=True),
        _make_torso_lean_32bit(idle_raw, lean_px=2.0, crouch_sy=1.0, waist_anchor=True),
        _make_torso_lean_32bit(idle_raw, lean_px=1.0, crouch_sy=1.0, waist_anchor=True),
        _finalize(idle_raw, waist_anchor=True),
        _make_torso_lean_32bit(idle_raw, lean_px=-1.0, crouch_sy=1.0, waist_anchor=True),
    ]
    w1 = _finalize(_normalize_exact_height(b0[1], h32), waist_anchor=True)
    w2 = _finalize(_normalize_exact_height(b0[2], h32), waist_anchor=True)
    w3 = _finalize(_normalize_exact_height(b0[3], h32), waist_anchor=True)
    walk_frames = [w1, w2, w3, w2]

    r1 = _finalize(_normalize_exact_height(b0[4], h32), waist_anchor=True)
    r2 = _finalize(_normalize_exact_height(b1[0], h32), waist_anchor=True)
    run_frames = [r1, r2]

    punch_frames = [
        _make_torso_lean_32bit(p_wind_raw, lean_px=-5.0, crouch_sy=1.0),
        _finalize(p_wind_raw),
        _make_torso_lean_32bit(p_ext_raw, lean_px=6.0, crouch_sy=0.98),
        _make_torso_lean_32bit(p_ext_raw, lean_px=10.0, crouch_sy=0.97),
        _finalize(p_ext_raw),
        _make_torso_lean_32bit(p_wind_raw, lean_px=2.0, crouch_sy=1.0),
        _finalize(idle_raw),
    ]
    k_ch = _normalize_exact_height(b0[1], h32)
    kick_frames = [
        _make_torso_lean_32bit(k_ch, lean_px=-4.0, crouch_sy=1.0),
        _make_torso_lean_32bit(k_ext_raw, lean_px=-6.0, crouch_sy=0.99),
        _finalize(k_ext_raw),
        _finalize(k_ext_raw),
        _make_torso_lean_32bit(k_ch, lean_px=-2.0, crouch_sy=1.0),
        _finalize(idle_raw),
    ]
    st_up_raw = _normalize_exact_height(b0[1], h32)
    st_dn_raw = _normalize_exact_height(b0[3], h32)
    stomp_frames = [
        _make_torso_lean_32bit(st_up_raw, lean_px=-5.0, crouch_sy=1.0),
        _make_torso_lean_32bit(st_up_raw, lean_px=-3.0, crouch_sy=1.02),
        _make_torso_lean_32bit(st_dn_raw, lean_px=6.0, crouch_sy=0.91),
        _make_torso_lean_32bit(st_dn_raw, lean_px=9.0, crouch_sy=0.86),
        _make_torso_lean_32bit(st_dn_raw, lean_px=5.0, crouch_sy=0.94),
        _finalize(idle_raw),
    ]
    block_raw = idle_raw
    boxer_ex_path = _discover_variant_sheet(assets_dir, entry, "boxer_extras")
    if boxer_ex_path is not None:
        ex_grid, _ = _slice_grid_raw(
            boxer_ex_path,
            rows_n=1,
            cols_n=2,
            target_h_32=h32,
            scale=scale,
            fixed_cells=True,
            stabilize_rows=(0,),
            preserve_bright_green=keep_green,
        )
        if ex_grid and ex_grid[0] and ex_grid[0][0].get_height() >= 16:
            block_raw = _normalize_exact_height(ex_grid[0][0], h32)
    dive_raw = None
    gut_raw = hit_raw

    # Auto-upgrade from 3x5 Fluid Sheet if present (pure native frames — NEVER mixed with base sheet!)
    fluid_path, strip_grid = _discover_fluid_sheet(assets_dir, entry)
    if fluid_path is not None:
        f_raw, _ = _slice_3x5_raw(
            fluid_path,
            target_h_32=h32,
            scale=scale,
            fixed_cells=True,
            strip_grid=strip_grid,
            stabilize_rows=(0,),
            preserve_bright_green=keep_green,
        )
        f0, f1, f2 = f_raw[0], f_raw[1], f_raw[2]
        idle2_raw = _normalize_exact_height(f0[4], h32)
        idle_frames = [
            _finalize(idle_raw, waist_anchor=True),
            _finalize(idle_raw, waist_anchor=True),
            _finalize(idle2_raw, waist_anchor=True),
            _finalize(idle2_raw, waist_anchor=True),
        ]
        fw = [_finalize(_normalize_exact_height(f0[i], h32), waist_anchor=True) for i in range(4)]
        walk_frames = [fw[0], fw[1], fw[2], fw[3]]

        if wid in ("bret", "owen"):
            fr = [_finalize(_normalize_exact_height(f1[i], h32), waist_anchor=True) for i in range(4)]
            run_frames = [fr[0], fr[1], fr[2], fr[3]]
            fp_w = _normalize_exact_height(f2[1], h32)
            fp_e = _normalize_exact_height(f2[2], h32)
            fp_f = _normalize_exact_height(f2[3], h32)
            fk_ch = _normalize_exact_height(f2[4], h32)
            st_u = _finalize(_normalize_exact_height(f1[4], h32))
            st_d = _finalize(_normalize_exact_height(f2[0], h32))
            punch_frames = [
                _finalize(fp_w),
                _finalize(fp_e),
                _make_torso_lean_32bit(fp_e, lean_px=5.0, crouch_sy=0.98),
                _finalize(fp_f),
                _finalize(fp_w),
                _finalize(idle_raw),
            ]
            kick_frames = [
                _finalize(fk_ch),
                _make_torso_lean_32bit(k_ext_raw, lean_px=-4.0, crouch_sy=0.99),
                _finalize(k_ext_raw),
                _finalize(k_ext_raw),
                _finalize(fk_ch),
                _finalize(idle_raw),
            ]
            stomp_frames = [st_u, st_u, st_d, st_d, st_u]
            block_raw = idle2_raw
        else:
            fr = [_finalize(_normalize_exact_height(f1[i], h32), waist_anchor=True) for i in range(3)]
            run_frames = [fr[0], fr[1], fr[2], fr[1]]
            fp_w = _normalize_exact_height(f2[2], h32)
            fp_f = _normalize_exact_height(f2[3], h32)
            st_u = _finalize(_normalize_exact_height(f2[0], h32))
            st_d = _finalize(_normalize_exact_height(f2[1], h32))
            punch_frames = [
                _finalize(fp_w),
                _make_torso_lean_32bit(p_ext_raw, lean_px=7.0, crouch_sy=0.98),
                _finalize(p_ext_raw),
                _finalize(fp_f),
                _finalize(idle_raw),
            ]
            stomp_frames = [st_u, st_u, st_d, st_d, st_u]
            block_raw = _normalize_exact_height(f1[3], h32)
            dive_raw = f1[4]
            gut_raw = f2[4]

    # AUTO-DISCOVERY: Dedicated 4x4 16-Frame Locomotion Sheet (assets/<id>_loco16.png -> 8 Walk + 8 Run!)
    loco16_path = _discover_loco16_sheet(assets_dir, entry)
    if loco16_path is not None:
        l_grid, _ = _slice_grid_raw(
            loco16_path,
            rows_n=4,
            cols_n=4,
            target_h_32=h32,
            fixed_cells=True,
            stabilize_rows=(0, 1, 2, 3),
            preserve_bright_green=keep_green,
        )
        walk_raw_8 = l_grid[0] + l_grid[1]
        run_raw_8 = l_grid[2] + l_grid[3]
        walk_frames = [_finalize(_normalize_exact_height(s, h32), waist_anchor=True) for s in walk_raw_8]
        run_frames = [_finalize(_normalize_exact_height(s, h32), waist_anchor=True) for s in run_raw_8]

    # AUTO-DISCOVERY: Dedicated 4x4 16-Frame Combat Sheet (assets/<id>_combat16.png -> 6 Punch + 6 Kick + 4 Stomp!)
    combat16_path = _discover_combat16_sheet(assets_dir, entry)
    c16_flat: list[pygame.Surface] | None = None
    if combat16_path is not None:
        c_grid, _ = _slice_grid_raw(
            combat16_path,
            rows_n=4,
            cols_n=4,
            target_h_32=h32,
            scale=scale,
            fixed_cells=True,
            stabilize_rows=(0, 1, 2, 3),
            preserve_bright_green=keep_green,
        )
        c16_flat = c_grid[0] + c_grid[1] + c_grid[2] + c_grid[3]
        punch_frames = [_finalize(_normalize_exact_height(s, h32)) for s in c16_flat[0:6]]
        kick_frames = [_finalize(_normalize_exact_height(s, h32)) for s in c16_flat[6:12]]
        stomp_frames = [_finalize(_normalize_exact_height(s, h32)) for s in c16_flat[12:16]]
        # Also upgrade punch_cross, haymaker, clothesline & kick_ext from native combat16 peak poses!
        p_wind_raw = _normalize_exact_height(c16_flat[0], h32)
        p_ext_raw = _normalize_exact_height(c16_flat[3], h32)
        k_ext_raw = _normalize_exact_height(c16_flat[9], h32)

    # Crisp unblended Combo Cross, Haymaker & Running Clothesline!
    punch_cross_frames = [
        _make_torso_lean_32bit(p_wind_raw, lean_px=-4.0, crouch_sy=0.98),
        _make_torso_lean_32bit(p_ext_raw, lean_px=11.0, crouch_sy=0.95),
        _make_torso_lean_32bit(p_ext_raw, lean_px=13.0, crouch_sy=0.94),
        _make_torso_lean_32bit(p_ext_raw, lean_px=7.0, crouch_sy=0.97),
        _make_torso_lean_32bit(p_wind_raw, lean_px=1.0, crouch_sy=0.99),
        _finalize(idle_raw),
    ]
    haymaker_frames = [
        _make_torso_lean_32bit(p_wind_raw, lean_px=-8.0, crouch_sy=0.97),
        _make_torso_lean_32bit(p_wind_raw, lean_px=-4.0, crouch_sy=0.98),
        _make_torso_lean_32bit(p_ext_raw, lean_px=12.0, crouch_sy=0.93),
        _make_torso_lean_32bit(p_ext_raw, lean_px=17.0, crouch_sy=0.91),
        _make_torso_lean_32bit(p_ext_raw, lean_px=13.0, crouch_sy=0.93),
        _make_torso_lean_32bit(p_ext_raw, lean_px=6.0, crouch_sy=0.97),
        _finalize(idle_raw),
    ]
    clothesline_frames = [
        _make_torso_lean_32bit(p_ext_raw, lean_px=9.0, crouch_sy=0.94),
        _make_torso_lean_32bit(p_ext_raw, lean_px=15.0, crouch_sy=0.91),
        _make_torso_lean_32bit(p_ext_raw, lean_px=16.0, crouch_sy=0.91),
        _make_torso_lean_32bit(p_ext_raw, lean_px=12.0, crouch_sy=0.93),
        _make_torso_lean_32bit(p_ext_raw, lean_px=6.0, crouch_sy=0.96),
        _finalize(idle_raw),
    ]
    # Dedicated 32-Bit Arcade Taunt, Top-Rope Crouch & Hand-Over-Hand Climb Poses!
    taunt_frames = [
        _make_torso_lean_32bit(idle_raw, lean_px=-3.0, crouch_sy=0.97, waist_anchor=True),
        _make_torso_lean_32bit(lift_raw, lean_px=-2.0, crouch_sy=1.00, waist_anchor=True),
        _make_torso_lean_32bit(lift_raw, lean_px=3.0, crouch_sy=1.02, waist_anchor=True),
        _make_torso_lean_32bit(lift_raw, lean_px=-2.0, crouch_sy=1.00, waist_anchor=True),
    ]
    top_rope_ready = _make_torso_lean_32bit(grapple_raw, lean_px=9.0, crouch_sy=0.84)
    climb_l = _make_climb_32bit(lift_raw, side=1)
    climb_r = _make_climb_32bit(lift_raw, side=-1)

    # Crisp defensive block stance (zero vertical bounce!)
    block_frames = [
        _make_torso_lean_32bit(block_raw, lean_px=-2.0, crouch_sy=0.96, waist_anchor=True),
        _make_torso_lean_32bit(block_raw, lean_px=-3.0, crouch_sy=0.96, waist_anchor=True),
    ]

    # Crisp unblended hit-stun whiplash, gut-hit fold & progressive get-up!
    hit_norm = _normalize_exact_height(hit_raw, h32)
    gut_norm = _normalize_exact_height(gut_raw, h32)
    hit_frames = [
        _make_torso_lean_32bit(hit_norm, lean_px=-12.0, crouch_sy=0.95),
        _make_torso_lean_32bit(hit_norm, lean_px=-8.0, crouch_sy=0.97),
        _make_torso_lean_32bit(hit_norm, lean_px=-4.0, crouch_sy=0.99),
        _finalize(hit_norm),
        _make_torso_lean_32bit(idle_raw, lean_px=-2.0, crouch_sy=1.0),
    ]
    gut_frames = [
        _make_torso_lean_32bit(gut_norm, lean_px=14.0, crouch_sy=0.86),
        _make_torso_lean_32bit(gut_norm, lean_px=10.0, crouch_sy=0.90),
        _make_torso_lean_32bit(gut_norm, lean_px=6.0, crouch_sy=0.94),
        _make_torso_lean_32bit(gut_norm, lean_px=2.0, crouch_sy=0.97),
        _finalize(idle_raw),
    ]
    getup_frames = [
        _make_squashed_32bit(down_raw, 0.94, 1.12),
        _make_squashed_32bit(kneel_raw, 1.10, 0.76),
        _finalize(kneel_raw),
        _make_torso_lean_32bit(grapple_raw, lean_px=12.0, crouch_sy=0.82),
        _make_torso_lean_32bit(grapple_raw, lean_px=6.0, crouch_sy=0.92),
        _make_torso_lean_32bit(idle_raw, lean_px=2.0, crouch_sy=1.0),
    ]

    # Auto-discover dedicated 4x4 (16-frame) Grapple & Throw Sheet BEFORE building tug/rotation banks!
    g16_path = _discover_grapple16_sheet(assets_dir, entry)
    g16_raw: dict[str, pygame.Surface] = {}
    if g16_path is not None:
        g_grid, _ = _slice_grid_raw(
            g16_path,
            rows_n=4,
            cols_n=4,
            target_h_32=h32,
            scale=None,
            fixed_cells=True,
            stabilize_rows=(),
            preserve_bright_green=keep_green,
        )
        for ridx, row_keys in enumerate(GRAPPLE16_SHEET_KEYS):
            for cidx, pose_name in enumerate(row_keys):
                cell_s = g_grid[ridx][cidx]
                if pose_name == "grapple_reach":
                    cell_s = _normalize_exact_height(cell_s, h32)
                g16_raw[pose_name] = cell_s

    # 15-frame crisp planted-boot Tug-of-War grapple struggle (uses native grapple16 resist/lock/drive when available!)
    if g16_raw:
        g_res_r = g16_raw["grapple_resist"]
        g_lck_r = g16_raw["grapple_lock"]
        g_drv_r = g16_raw["grapple_drive"]
        grapple_tug_frames = [
            _make_torso_lean_32bit(g_res_r, lean_px=-6.0, crouch_sy=0.95),
            _make_torso_lean_32bit(g_res_r, lean_px=-4.0, crouch_sy=0.96),
            _make_torso_lean_32bit(g_res_r, lean_px=-2.0, crouch_sy=0.97),
            _finalize(g_res_r),
            _make_torso_lean_32bit(g_lck_r, lean_px=-4.0, crouch_sy=0.96),
            _make_torso_lean_32bit(g_lck_r, lean_px=-2.0, crouch_sy=0.97),
            _make_torso_lean_32bit(g_lck_r, lean_px=-1.0, crouch_sy=0.98),
            _finalize(g_lck_r),
            _make_torso_lean_32bit(g_lck_r, lean_px=1.0, crouch_sy=0.98),
            _make_torso_lean_32bit(g_lck_r, lean_px=3.0, crouch_sy=0.97),
            _make_torso_lean_32bit(g_lck_r, lean_px=5.0, crouch_sy=0.96),
            _finalize(g_drv_r),
            _make_torso_lean_32bit(g_drv_r, lean_px=2.0, crouch_sy=0.96),
            _make_torso_lean_32bit(g_drv_r, lean_px=4.0, crouch_sy=0.95),
            _make_torso_lean_32bit(g_drv_r, lean_px=6.0, crouch_sy=0.94),
        ]
        grapple_final = _finalize(g_lck_r)
    else:
        grapple_tug_frames = [
            _make_torso_lean_32bit(
                grapple_raw,
                lean_px=float(lpx),
                crouch_sy=0.95 - abs(lpx) * 0.005,
            )
            for lpx in range(-14, 15, 2)
        ]
        grapple_final = _finalize(grapple_raw)
    # Genesis $8000 Interleaved Reaching-Arm Overlay (matched 1:1 to grapple & grapple_tug!)
    grapple_arm_wrap_frames = [_make_grapple_arm_wrap_32bit(grapple_final)]
    grapple_tug_wrap_frames = [_make_grapple_arm_wrap_32bit(gt) for gt in grapple_tug_frames]

    # Dedicated Selling Poses (Dizzy Wobble, Corner Slump, Rope Rebound Brace) & 3/4 Depth Walks!
    dizzy_frames = [
        _make_torso_lean_32bit(hit_norm, lean_px=-10.0, crouch_sy=0.94),
        _make_torso_lean_32bit(hit_norm, lean_px=-2.0, crouch_sy=0.96),
        _make_torso_lean_32bit(gut_norm, lean_px=9.0, crouch_sy=0.93),
        _make_torso_lean_32bit(hit_norm, lean_px=1.0, crouch_sy=0.96),
    ]
    corner_stun_frame = _make_torso_lean_32bit(hit_norm, lean_px=-12.0, crouch_sy=0.88)
    rope_brace_frame = _make_torso_lean_32bit(hit_norm, lean_px=-13.0, crouch_sy=0.92)
    walk_src = [fr for fr, _ in walk_frames]
    walk_toward_frames = [_make_depth_walk_32bit(fr, h32, away=False) for fr in walk_src]
    walk_away_frames = [_make_depth_walk_32bit(fr, h32, away=True) for fr in walk_src]
    walk_back_frames: list[tuple[pygame.Surface, int]] | None = None
    turn_pivot_frames: list[tuple[pygame.Surface, int]] | None = None
    guard_step_frames: list[tuple[pygame.Surface, int]] | None = None

    # AUTO-DISCOVERY: Optional 4x4 Multi-Angle Locomotion Sheet (assets/<id>_angles16.png):
    #   Row 0: 4 Front-3/4 walk_toward frames   | Row 1: 4 Rear-3/4 walk_away frames
    #   Row 2: 4 Dedicated Backpedal frames     | Row 3: [0..1] Pivot-Turn, [2..3] Guard-Step
    angles16_path = _discover_angles16_sheet(assets_dir, entry)
    if angles16_path is not None:
        a_grid, _ = _slice_grid_raw(
            angles16_path,
            rows_n=4,
            cols_n=4,
            target_h_32=h32,
            fixed_cells=True,
            stabilize_rows=(0, 1, 2, 3),
            preserve_bright_green=keep_green,
        )
        walk_toward_frames = [_finalize(_normalize_exact_height(s, h32), waist_anchor=True) for s in a_grid[0]]
        walk_away_frames = [_finalize(_normalize_exact_height(s, h32), waist_anchor=True) for s in a_grid[1]]
        walk_back_frames = [_finalize(_normalize_exact_height(s, h32), waist_anchor=True) for s in a_grid[2]]
        turn_pivot_frames = [_finalize(_normalize_exact_height(s, h32), waist_anchor=True) for s in a_grid[3][:2]]
        guard_step_frames = [_finalize(_normalize_exact_height(s, h32), waist_anchor=True) for s in a_grid[3][2:4]]

    w_dict: dict[str, dict] = {
        "idle": _pair_flips(idle_frames),
        "walk": _pair_flips(walk_frames),
        "walk_toward": _pair_flips(walk_toward_frames),
        "walk_away": _pair_flips(walk_away_frames),
        "run": _pair_flips(run_frames),
        "block": _pair_flips(block_frames),
        "dive": _pair_flips([_finalize(dive_raw) if dive_raw is not None else _make_rotated_32bit(hit_raw, 270)]),
        "punch": _pair_flips(punch_frames),
        "punch_cross": _pair_flips(punch_cross_frames),
        "haymaker": _pair_flips(haymaker_frames),
        "clothesline": _pair_flips(clothesline_frames),
        "taunt": _pair_flips(taunt_frames),
        "top_rope_ready": _pair_flips([top_rope_ready]),
        "climb_l": _pair_flips([climb_l]),
        "climb_r": _pair_flips([climb_r]),
        "dizzy": _pair_flips(dizzy_frames),
        "corner_stun": _pair_flips([corner_stun_frame]),
        "rope_brace": _pair_flips([rope_brace_frame]),
        "kick": _pair_flips(kick_frames),
        "stomp": _pair_flips(stomp_frames),
        "gut_hit": _pair_flips(gut_frames),
        "grapple": _pair_flips([grapple_final]),
        "grapple_arm_wrap": _pair_flips(grapple_arm_wrap_frames),
        "grapple_tug": _pair_flips(grapple_tug_frames),
        "grapple_tug_wrap": _pair_flips(grapple_tug_wrap_frames),
        "lift": _pair_flips([_finalize(lift_raw)]),
        "hit": _pair_flips(hit_frames),
        "fall": _pair_flips([_finalize(fall_raw)]),
        "down": _pair_flips([_finalize(down_raw)]),
        "getup": _pair_flips(getup_frames),
    }
    if walk_back_frames:
        w_dict["walk_back"] = _pair_flips(walk_back_frames)
    if turn_pivot_frames:
        w_dict["turn_pivot"] = _pair_flips(turn_pivot_frames)
    if guard_step_frames:
        w_dict["guard_step"] = _pair_flips(guard_step_frames)

    # Auto-discover dedicated Phase 2-3 Neutral Grapple & Throw 15-pose sheet (or upgrade from 16-frame grapple16!)
    neutral_path = _discover_neutral_sheet(assets_dir, wid)
    if neutral_path is not None:
        n_raw, _ = _slice_3x5_raw(neutral_path, target_h_32=h32, scale=scale, fixed_cells=True, stabilize_rows=(0, 1))
        for ridx, row_keys in enumerate(NEUTRAL_SHEET_KEYS):
            for cidx, pose_name in enumerate(row_keys):
                w_dict[pose_name] = _pair_flips([_finalize(n_raw[ridx][cidx])])
        extra_rot_sources = {
            "vic_cradled": n_raw[2][0],
            "vic_suplex_vert": n_raw[2][3],
            "suplex_bridge": n_raw[1][2],
        }
    else:
        g_src = g16_raw.get("grapple_lock", grapple_raw)
        scoop_src = g16_raw.get("scoop_crouch")
        overhead_src = g16_raw.get("overhead_hold")
        sup_hold_src = g16_raw.get("suplex_hold")
        sup_bridge_src = g16_raw.get("suplex_bridge")
        whip_src = g16_raw.get("whip_hurl")
        vic_crad_src = g16_raw.get("vic_cradled")
        vic_bnc_src = g16_raw.get("vic_mat_bounce")
        facelock_src = g16_raw.get("grapple_hold_dom")
        vic_fl_src = g16_raw.get("grapple_headlock_vic")

        w_dict["scoop_crouch"] = _pair_flips([_finalize(scoop_src) if scoop_src is not None else _make_torso_lean_32bit(g_src, lean_px=10, crouch_sy=0.86)])
        w_dict["cradle_lift"] = _pair_flips([_finalize(overhead_src) if overhead_src is not None else _make_squashed_32bit(lift_raw, 1.03, 0.96)])
        w_dict["overhead_hold"] = _pair_flips([_finalize(overhead_src) if overhead_src is not None else _finalize(lift_raw)])
        w_dict["slam_drive"] = _pair_flips([_make_torso_lean_32bit(g16_raw.get("grapple_drive", g_src), lean_px=12, crouch_sy=0.88)])
        w_dict["whip_hurl"] = _pair_flips([_finalize(whip_src) if whip_src is not None else _make_torso_lean_32bit(p_ext_raw, lean_px=13, crouch_sy=0.92)])
        w_dict["facelock"] = _pair_flips([_finalize(facelock_src) if facelock_src is not None else _make_torso_lean_32bit(g_src, lean_px=6, crouch_sy=0.96)])
        w_dict["suplex_hold"] = _pair_flips([_finalize(sup_hold_src) if sup_hold_src is not None else _finalize(lift_raw)])
        w_dict["suplex_bridge"] = _pair_flips([_finalize(sup_bridge_src) if sup_bridge_src is not None else _make_rotated_32bit(lift_raw, 60)])
        w_dict["backdrop_duck"] = _pair_flips([_make_torso_lean_32bit(scoop_src if scoop_src is not None else g_src, lean_px=14, crouch_sy=0.82)])
        w_dict["whip_pull"] = _pair_flips([_make_torso_lean_32bit(g16_raw.get("grapple_resist", g_src), lean_px=-10, crouch_sy=0.94)])
        w_dict["vic_cradled"] = _pair_flips([_finalize(vic_crad_src) if vic_crad_src is not None else _finalize(hit_raw)])
        w_dict["vic_overhead_flat"] = _pair_flips([_finalize(down_raw)])
        w_dict["vic_facelocked"] = _pair_flips([_finalize(vic_fl_src) if vic_fl_src is not None else _make_torso_lean_32bit(gut_raw, lean_px=12, crouch_sy=0.88)])
        w_dict["vic_suplex_vert"] = _pair_flips([_finalize(vic_crad_src) if vic_crad_src is not None else _finalize(hit_raw)])
        w_dict["vic_mat_bounce"] = _pair_flips([_finalize(vic_bnc_src) if vic_bnc_src is not None else _make_squashed_32bit(down_raw, 0.94, 1.14)])
        extra_rot_sources = {
            "vic_cradled": vic_crad_src if vic_crad_src is not None else hit_raw,
            "vic_facelocked": vic_fl_src if vic_fl_src is not None else gut_raw,
            "vic_suplex_vert": vic_crad_src if vic_crad_src is not None else hit_raw,
            "vic_overhead_flat": down_raw,
        }

    # Attach all dedicated 16-frame grapple16 sheet poses directly into w_dict!
    if g16_raw:
        for pose_name, raw_cell in g16_raw.items():
            w_dict[pose_name] = _pair_flips([_finalize(raw_cell)])
        w_dict["waistlock_vic"] = w_dict["grapple_headlock_vic"]

    # FULL 72-COMPASS-ANGLE BANK (every 5 degrees!) for crisp, silky throws, flips, suplexes & dives!
    full_72_sources = {
        "fall": fall_raw,
        "hit": hit_raw,
        "vic_cradled": extra_rot_sources["vic_cradled"],
        "vic_suplex_vert": extra_rot_sources["vic_suplex_vert"],
    }
    for pose_k, raw_src in full_72_sources.items():
        for ang in COMPASS_72:
            if ang == 0:
                continue
            if pose_k == "hit" and ang >= 330:
                fwd = 360 - ang
                w_dict[f"{pose_k}:{ang}"] = _pair_flips([
                    _make_torso_lean_32bit(raw_src, lean_px=fwd * 0.42, crouch_sy=1.0 - fwd * 0.0024)
                ])
            else:
                w_dict[f"{pose_k}:{ang}"] = _pair_flips([
                    _make_rotated_32bit(raw_src, ang, foot_anchor=(ang <= 30 or ang >= 330))
                ])

    # 36-COMPASS-ANGLE BANK (every 10 degrees!) for secondary victim poses
    for pose_k, raw_src in (
        ("gut_hit", gut_raw),
        ("down", down_raw),
        ("vic_facelocked", extra_rot_sources.get("vic_facelocked", gut_raw)),
        ("vic_overhead_flat", extra_rot_sources.get("vic_overhead_flat", down_raw)),
    ):
        for ang in COMPASS_36:
            if ang == 0:
                continue
            rk = f"{pose_k}:{ang}"
            if rk not in w_dict:
                w_dict[rk] = _pair_flips([_make_rotated_32bit(raw_src, ang, foot_anchor=(ang <= 30 or ang >= 330))])

    # FULL 5-DEGREE PLANTED-BOOT ATTACKER LEANS (-30..+30 deg = 12 crisp angles per pose!)
    lean_specs = {
        "grapple": (g16_raw.get("grapple_lock", grapple_raw), 0.36, 0.0028),
        "scoop_crouch": (g16_raw.get("scoop_crouch", grapple_raw), 0.44, 0.0046),
        "slam_drive": (g16_raw.get("grapple_drive", grapple_raw), 0.52, 0.0046),
        "backdrop_duck": (g16_raw.get("scoop_crouch", grapple_raw), 0.60, 0.0072),
        "facelock": (g16_raw.get("grapple_hold_dom", grapple_raw), 0.38, 0.0034),
        "whip_pull": (g16_raw.get("grapple_resist", grapple_raw), 0.44, 0.0022),
        "whip_hurl": (g16_raw.get("whip_hurl", p_ext_raw), 0.52, 0.0030),
    }
    for pose_k, (raw_src, k_lean, k_crouch) in lean_specs.items():
        for signed_deg in (-30, -25, -20, -15, -10, -5, 5, 10, 15, 20, 25, 30):
            ang = signed_deg % 360
            lpx = -signed_deg * k_lean
            csy = max(0.75, 1.0 - abs(signed_deg) * k_crouch)
            w_dict[f"{pose_k}:{ang}"] = _pair_flips([_make_torso_lean_32bit(raw_src, lean_px=lpx, crouch_sy=csy)])

    w_dict["grapple_push"] = _pair_flips([_finalize(g16_raw["grapple_drive"]) if "grapple_drive" in g16_raw else _make_torso_lean_32bit(grapple_raw, lean_px=9, crouch_sy=0.92)])
    w_dict["grapple_low"] = _pair_flips([_finalize(g16_raw["scoop_crouch"]) if "scoop_crouch" in g16_raw else _make_torso_lean_32bit(grapple_raw, lean_px=12, crouch_sy=0.87)])
    w_dict["grapple_brace"] = _pair_flips([_finalize(g16_raw["grapple_resist"]) if "grapple_resist" in g16_raw else _make_torso_lean_32bit(grapple_raw, lean_px=-7, crouch_sy=0.94)])

    # Full 5-degree Suplex Bridge progression (5..90) + lift/suplex_hold (5..60)!
    sup_h_src = g16_raw.get("suplex_hold", lift_raw)
    sup_b_native = g16_raw.get("suplex_bridge")
    for ang in range(5, 95, 5):
        if ang <= 30:
            lpx = -ang * 0.38
            csy = 1.0 - ang * 0.0018
            w_dict[f"lift:{ang}"] = _pair_flips([_make_torso_lean_32bit(lift_raw, lean_px=lpx, crouch_sy=csy)])
            w_dict[f"suplex_hold:{ang}"] = _pair_flips([_make_torso_lean_32bit(sup_h_src, lean_px=lpx, crouch_sy=csy)])
        elif ang <= 60:
            w_dict[f"lift:{ang}"] = _pair_flips([_make_rotated_32bit(lift_raw, ang, foot_anchor=False)])
            w_dict[f"suplex_hold:{ang}"] = _pair_flips([_make_rotated_32bit(sup_h_src, ang, foot_anchor=False)])
        if sup_b_native is not None and ang >= 50:
            # Native suplex_bridge is already authored at ~55 deg arch — apply only residual delta (0 double-rotation!)
            delta_ang = (ang - 55) % 360
            w_dict[f"suplex_bridge:{ang}"] = _pair_flips([_make_rotated_32bit(sup_b_native, delta_ang, foot_anchor=False)])
        else:
            w_dict[f"suplex_bridge:{ang}"] = _pair_flips([_make_rotated_32bit(sup_h_src, ang, foot_anchor=(ang <= 30))])

    # Auto-discover dedicated 4x4 (16-frame) Ground, Aerial & Match-Prop Sheet!
    ag16_path = _discover_aerial_ground16_sheet(assets_dir, entry)
    ag16_raw: dict[str, pygame.Surface] = {}
    if ag16_path is not None:
        ag_grid, _ = _slice_grid_raw(
            ag16_path,
            rows_n=4,
            cols_n=4,
            target_h_32=h32,
            scale=scale,
            fixed_cells=True,
            stabilize_rows=(),
            preserve_bright_green=keep_green,
        )
        for ridx, row_keys in enumerate(AERIAL_GROUND16_SHEET_KEYS):
            for cidx, pose_name in enumerate(row_keys):
                ag16_raw[pose_name] = ag_grid[ridx][cidx]

    w_dict["piledriver_sit"] = _pair_flips([_finalize(g16_raw["piledriver_sit"]) if "piledriver_sit" in g16_raw else _make_rotated_32bit(fall_raw, 330, foot_anchor=True)])
    w_dict["kick_ext"] = _pair_flips([_finalize(k_ext_raw)])
    stomp_mid_idx = min(len(stomp_frames) - 1, max(0, len(stomp_frames) // 2))
    w_dict["stomp_down"] = _pair_flips([stomp_frames[stomp_mid_idx]])

    if ag16_raw:
        # Replace generic rotated/squashed aerial, ground & match-prop poses with crisp native 16-frame art!
        for pose_name, raw_cell in ag16_raw.items():
            use_waist = pose_name in ("top_rope_ready", "climb_l", "climb_belt_reach")
            use_center = pose_name in ("elbow_dive", "elbow_impact", "dive_apex", "dive_drop", "dropkick", "roll_tuck", "roll_belly")
            if use_center:
                spr = _quantize_32bit_arcade(raw_cell)
                w_dict[pose_name] = _pair_flips([(spr, spr.get_width() // 2)])
            else:
                w_dict[pose_name] = _pair_flips([_finalize(raw_cell, waist_anchor=use_waist)])
        # Build alternating right-hand climb rung cleanly by mirroring native climb_l horizontally!
        cl_surf, cl_ax = w_dict["climb_l"]["R"][0]
        cr_surf = pygame.transform.flip(cl_surf, True, False)
        w_dict["climb_r"] = _pair_flips([(cr_surf, cr_surf.get_width() - cl_ax)])
        # Pre-bake angled hair_pull_reach leans (-30..+30 deg) for HAIR PULL timeline!
        hp_src = ag16_raw["hair_pull_reach"]
        for signed_deg in (-30, -25, -20, -15, -10, -5, 5, 10, 15, 20, 25, 30):
            ang = signed_deg % 360
            w_dict[f"hair_pull_reach:{ang}"] = _pair_flips([
                _make_torso_lean_32bit(hp_src, lean_px=-signed_deg * 0.36, crouch_sy=max(0.80, 1.0 - abs(signed_deg) * 0.003))
            ])
        # Roll recovery cleanly reuses curled roll_tuck mirrored horizontally for 360-deg visual roll feel
        rt_surf, rt_ax = w_dict["roll_tuck"]["R"][0]
        rr_surf = pygame.transform.flip(rt_surf, True, False)
        w_dict["roll_recover"] = _pair_flips([(rr_surf, rr_surf.get_width() - rt_ax)])
        w_dict["dive"] = w_dict["dive_apex"]
    else:
        w_dict["dropkick"] = _pair_flips([_make_rotated_32bit(k_ext_raw, 30)])
        w_dict["dive_launch"] = _pair_flips([_make_torso_lean_32bit(lift_raw, lean_px=14, crouch_sy=0.94)])
        w_dict["dive_apex"] = _pair_flips([_make_rotated_32bit(hit_raw, 270)])
        w_dict["dive_drop"] = _pair_flips([_make_rotated_32bit(hit_raw, 240)])
        w_dict["pin_cover"] = _pair_flips([_make_pin_cover_32bit(kneel_raw)])

    # Auto-discover dedicated 4x4 (16-frame) Standard RR Throws & Fouls Sheet (assets/<id>_throws16.png)!
    t16_path = _discover_throws16_sheet(assets_dir, entry)
    if t16_path is not None:
        t_grid, _ = _slice_grid_raw(
            t16_path,
            rows_n=4,
            cols_n=4,
            target_h_32=h32,
            scale=scale,
            fixed_cells=True,
            stabilize_rows=(),
            preserve_bright_green=keep_green,
        )
        t16_raw: dict[str, pygame.Surface] = {}
        for ridx, row_keys in enumerate(THROWS16_SHEET_KEYS):
            for cidx, pose_name in enumerate(row_keys):
                t16_raw[pose_name] = t_grid[ridx][cidx]
                w_dict[pose_name] = _pair_flips([_finalize(t_grid[ridx][cidx])])
        # Pre-bake stepped angle leans (-30..+30) on throw poses used with dynamic angles in MOVE_TIMELINES!
        for lk in (
            "headbutt_cock", "headbutt_smash", "eye_rake_wind", "eye_rake_swipe",
            "choke_grab", "choke_wrench", "atomic_scoop", "atomic_knee_spike",
            "hiptoss_pivot", "hiptoss_hurl", "backdrop_duck", "backdrop_launch",
            "vic_blinded", "vic_choked", "vic_tailbone_hop",
        ):
            src_t = t16_raw[lk]
            for signed_deg in (-30, -15, 15, 30):
                ang = signed_deg % 360
                w_dict[f"{lk}:{ang}"] = _pair_flips([
                    _make_torso_lean_32bit(src_t, lean_px=-signed_deg * 0.36, crouch_sy=max(0.80, 1.0 - abs(signed_deg) * 0.0028))
                ])

    # Auto-discover dedicated 4x4 (16-frame) Selling, Recovery & Taunt Sheet (assets/<id>_sell_taunt16.png)!
    st16_path = _discover_sell_taunt16_sheet(assets_dir, entry)
    if st16_path is not None:
        st_grid, _ = _slice_grid_raw(
            st16_path,
            rows_n=4,
            cols_n=4,
            target_h_32=h32,
            scale=scale,
            fixed_cells=True,
            stabilize_rows=(),
            preserve_bright_green=keep_green,
        )
        st_map: dict[str, tuple[pygame.Surface, int]] = {}
        for ridx, row_keys in enumerate(SELL_TAUNT16_SHEET_KEYS):
            for cidx, pose_name in enumerate(row_keys):
                use_w = pose_name in ("dizzy_sway_l", "dizzy_sway_r", "taunt_prep", "taunt_peak", "celebrate_arms", "celebrate_belt")
                st_map[pose_name] = _finalize(st_grid[ridx][cidx], waist_anchor=use_w)
                w_dict[pose_name] = _pair_flips([st_map[pose_name]])
        # Upgrade live multi-frame hit, gut_hit, dizzy, corner_stun, rope_brace, getup, taunt & celebrate!
        w_dict["hit"] = _pair_flips([
            st_map["hit_snap"],
            st_map["hit_snap"],
            st_map["hit_stagger"],
            st_map["hit_stagger"],
            _finalize(idle_raw),
        ])
        w_dict["gut_hit"] = _pair_flips([
            st_map["gut_fold"],
            st_map["gut_fold"],
            st_map["gut_clutch"],
            st_map["gut_clutch"],
            _finalize(idle_raw),
        ])
        w_dict["dizzy"] = _pair_flips([
            st_map["dizzy_sway_l"],
            st_map["hit_stagger"],
            st_map["dizzy_sway_r"],
            st_map["hit_stagger"],
        ])
        w_dict["corner_stun"] = _pair_flips([st_map["corner_stun"]])
        w_dict["rope_brace"] = _pair_flips([st_map["rope_brace"]])
        w_dict["getup"] = _pair_flips([
            st_map["getup_elbow"],
            st_map["getup_knee"],
            st_map["getup_push"],
            st_map["getup_rise"],
            _finalize(idle_raw),
        ])
        w_dict["taunt"] = _pair_flips([
            st_map["taunt_prep"],
            st_map["taunt_peak"],
            st_map["taunt_peak"],
            st_map["taunt_prep"],
        ])
        w_dict["celebrate"] = _pair_flips([
            st_map["celebrate_arms"],
            st_map["celebrate_belt"],
            st_map["celebrate_belt"],
            st_map["celebrate_arms"],
        ])
    else:
        w_dict["celebrate"] = w_dict["taunt"]

    # Auto-discover dedicated 4x4 (16-frame) Signature Finisher Sheet (assets/<id>_finisher16.png)!
    fin16_path = _discover_finisher16_sheet(assets_dir, entry)
    if fin16_path is not None:
        fn_grid, _ = _slice_grid_raw(
            fin16_path,
            rows_n=4,
            cols_n=4,
            target_h_32=h32,
            scale=scale,
            fixed_cells=True,
            stabilize_rows=(),
            preserve_bright_green=keep_green,
        )
        for ridx, row_keys in enumerate(FINISHER16_SHEET_KEYS):
            for cidx, pose_name in enumerate(row_keys):
                raw_fn = fn_grid[ridx][cidx]
                spr_fn = _quantize_32bit_arcade(raw_fn)
                # Horizontal/airborne climax cells center-anchor cleanly; grounded standing cells foot-anchor!
                w_fn, h_fn = spr_fn.get_size()
                ax_fn = (w_fn // 2) if (w_fn > h_fn * 1.15) else _compute_foot_anchor_x(spr_fn)
                w_dict[pose_name] = _pair_flips([(spr_fn, ax_fn)])

    return w_dict, scale


def _attach_runtime_grapple_poses(w_dict: dict) -> dict:
    """Ensure all 16-frame expansion pose keys exist in memory for all 24 legends
    without bumping CACHE_VERSION=26 (native 16-frame sheet art takes priority when present!)."""
    fallbacks = (
        ("grapple_reach", ("grapple_push", "grapple")),
        ("grapple_lock", ("grapple",)),
        ("grapple_drive", ("grapple_push", "grapple_low", "grapple")),
        ("grapple_resist", ("grapple_brace", "grapple")),
        ("grapple_hold_dom", ("facelock", "grapple_push", "grapple")),
        ("grapple_headlock_vic", ("vic_facelocked", "gut_hit", "grapple_brace", "grapple")),
        ("clinch_knee", ("stomp_down", "kick", "grapple_push", "grapple")),
        ("grapple_waistlock", ("grapple_low", "scoop_crouch", "grapple_push", "grapple")),
        ("waistlock_vic", ("grapple_headlock_vic", "gut_hit", "vic_facelocked", "grapple_brace", "grapple")),
        ("elbow_jump", ("overhead_hold", "lift")),
        ("elbow_dive", ("dive_apex", "dive")),
        ("elbow_impact", ("dive_drop", "down")),
        ("knee_drop_tuck", ("stomp_down", "kick")),
        ("knee_drop_land", ("piledriver_sit", "scoop_crouch")),
        ("roll_tuck", ("vic_mat_bounce", "down")),
        ("roll_belly", ("fall", "down")),
        ("roll_recover", ("vic_mat_bounce", "down")),
        ("hair_pull_reach", ("scoop_crouch", "grapple_low", "grapple")),
        ("climb_belt_reach", ("lift", "taunt", "climb_l")),
        ("headbutt_cock", ("whip_pull", "grapple_resist", "grapple")),
        ("headbutt_smash", ("slam_drive", "grapple_drive", "grapple")),
        ("eye_rake_wind", ("whip_pull", "grapple")),
        ("eye_rake_swipe", ("whip_hurl", "punch", "grapple")),
        ("choke_grab", ("grapple_hold_dom", "grapple")),
        ("choke_wrench", ("grapple_drive", "grapple")),
        ("vic_blinded", ("hit", "gut_hit")),
        ("vic_choked", ("gut_hit", "hit")),
        ("atomic_scoop", ("scoop_crouch", "grapple")),
        ("atomic_hoist", ("overhead_hold", "lift")),
        ("atomic_knee_spike", ("clinch_knee", "piledriver_sit")),
        ("vic_tailbone_hop", ("gut_hit", "dizzy")),
        ("hiptoss_pivot", ("whip_pull", "cradle_lift", "grapple")),
        ("hiptoss_hurl", ("whip_hurl", "slam_drive")),
        ("backdrop_launch", ("lift", "overhead_hold")),
        ("celebrate", ("taunt", "lift")),
    )
    for fk_idx in range(16):
        fk = f"fin_{fk_idx:02d}"
        if fk not in w_dict:
            fb_k = "taunt" if fk_idx < 4 else ("overhead_hold" if fk_idx < 8 else ("slam_drive" if fk_idx < 12 else "taunt"))
            if fb_k in w_dict:
                w_dict[fk] = w_dict[fb_k]
    for key, cands in fallbacks:
        if key not in w_dict:
            for c in cands:
                if c in w_dict and w_dict[c]:
                    w_dict[key] = w_dict[c]
                    break
    return w_dict


def _measure_pose_anchors_native(pose_name: str, spr: pygame.Surface, foot_ax: int) -> dict[str, list[float]]:
    """Measure real native-pixel contact anchors (dx from foot_ax, dy_up from bottom edge) for paired alignment."""
    w, h = spr.get_size()
    bb = spr.get_bounding_rect(min_alpha=96)
    if bb.w <= 2 or bb.h <= 2:
        bb = pygame.Rect(0, 0, max(2, w), max(2, h))

    def _band_x_edge(y_f0: float, y_f1: float, right: bool = True) -> float:
        y0 = max(0, min(h - 1, bb.y + int(bb.h * y_f0)))
        y1 = max(y0 + 1, min(h, bb.y + int(bb.h * y_f1)))
        sub = spr.subsurface(pygame.Rect(0, y0, w, y1 - y0))
        r = sub.get_bounding_rect(min_alpha=96)
        if r.w <= 1:
            return float(bb.right - 2 if right else bb.left + 2)
        return float((r.right - 2) if right else (r.left + 2))

    cx = bb.x + bb.w * 0.5
    # Ground-relative vertical helper: convert sprite Y -> dy_up from sprite bottom (h)
    def up(y_px: float) -> float:
        return round(float(h) - float(y_px), 1)

    def fx(x_px: float) -> float:
        return round(float(x_px) - float(foot_ax), 1)

    out: dict[str, list[float]] = {
        "foot": [0.0, 0.0],
        "waist": [fx(cx), up(bb.y + bb.h * 0.52)],
        "upper_back": [fx(cx), up(bb.y + bb.h * 0.34)],
        "mid_back": [fx(cx), up(bb.y + bb.h * 0.56)],
        "lower_back": [fx(cx), up(bb.y + bb.h * 0.62)],
        "head": [fx(_band_x_edge(0.05, 0.28, right=True) - bb.w * 0.12), up(bb.y + bb.h * 0.18)],
    }

    # Attacker contact anchors measured from actual pixel silhouette edges!
    hand_x = _band_x_edge(0.24, 0.54, right=True) - 3.0
    out["upper_hand"] = [fx(hand_x), up(bb.y + bb.h * 0.34)]
    out["lower_hand"] = [fx(hand_x - 4.0), up(bb.y + bb.h * 0.48)]
    out["wrist"] = [fx(hand_x), up(bb.y + bb.h * 0.38)]
    out["chest_cradle"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.38)]
    out["facelock_arm"] = [fx(_band_x_edge(0.28, 0.56, right=True) - 6.0), up(bb.y + bb.h * 0.42)]

    if pose_name in ("fg_bb_knee_ready", "fg_bb_knee_impact", "fg_bb_release"):
        # Measure the actual raised front thigh/knee surface on the right half of the half-kneel silhouette!
        knee_x = _band_x_edge(0.48, 0.78, right=True) - bb.w * 0.14
        # Scan downward at knee_x to find exact top pixel of the raised thigh ledge!
        kx_i = max(0, min(w - 1, int(round(knee_x))))
        top_y = bb.y + int(bb.h * 0.58)
        for yy in range(bb.y + int(bb.h * 0.44), min(h, bb.y + int(bb.h * 0.82))):
            if spr.get_at((kx_i, yy)).a >= 128:
                top_y = yy
                break
        out["knee_top"] = [fx(knee_x), up(top_y)]
    else:
        out["knee_top"] = [fx(cx + bb.w * 0.22), up(bb.y + bb.h * 0.60)]

    if pose_name == "fg_vic_bb_arch":
        # Measure the EXACT concave underside of the defender's arched lower back at center X!
        mx_i = max(0, min(w - 1, int(round(cx))))
        bot_y = bb.y + int(bb.h * 0.55)
        for yy in range(min(h - 1, bb.bottom - 1), max(0, bb.y), -1):
            if spr.get_at((mx_i, yy)).a >= 128:
                bot_y = yy
                break
        out["lower_back"] = [fx(cx), up(bot_y)]
    elif pose_name in ("vic_overhead_flat", "fg_vic_bs_descend", "fg_vic_bb_rolloff"):
        out["mid_back"] = [fx(cx), up(bb.bottom - max(3.0, bb.h * 0.16))]
        out["lower_back"] = [fx(cx), up(bb.bottom - max(3.0, bb.h * 0.16))]
    elif pose_name in ("vic_facelocked", "grapple_headlock_vic"):
        out["head"] = [fx(_band_x_edge(0.20, 0.50, right=True) - 5.0), up(bb.y + bb.h * 0.34)]
    elif pose_name == "fg_vic_ddt_pitch":
        out["head"] = [fx(_band_x_edge(0.24, 0.60, right=True) - 4.0), up(bb.y + bb.h * 0.42)]
    elif pose_name == "fg_vic_ddt_spike":
        # Canonical R has head/upper shoulders at the low RIGHT end near mat plane (mirrors to LEFT beside attacker!)
        out["head"] = [fx(_band_x_edge(0.62, 0.98, right=True) - 8.0), up(bb.bottom - max(4.0, bb.h * 0.14))]
    elif pose_name == "fg_ddt_fall":
        out["facelock_arm"] = [fx(_band_x_edge(0.32, 0.72, right=True) - 6.0), up(bb.y + bb.h * 0.56)]

    # Medium-damage grapple anatomical anchors (Headbutt forehead/shoulder, Suplex inverted back, Piledriver thigh pocket/crown)
    out["forehead"] = [fx(_band_x_edge(0.04, 0.22, right=True) - 2.0), up(bb.y + bb.h * 0.12)]
    out["shoulder_grip"] = [fx(_band_x_edge(0.18, 0.36, right=True) - 5.0), up(bb.y + bb.h * 0.28)]
    out["thigh_pocket"] = [fx(cx + bb.w * 0.14), up(bb.bottom - max(4.0, bb.h * 0.20))]
    out["crown"] = [fx(cx - bb.w * 0.10), up(bb.bottom - 2.0)]

    if pose_name in ("mg_sup_apex", "mg_sup_lift_mid"):
        out["facelock_arm"] = [fx(_band_x_edge(0.16, 0.44, right=True) - 6.0), up(bb.y + bb.h * 0.26)]
    elif pose_name in ("mg_vic_sup_near_inv", "mg_vic_sup_inverted"):
        out["upper_back"] = [fx(cx), up(bb.bottom - max(6.0, bb.h * 0.24))]
        out["waist"] = [fx(cx), up(bb.y + bb.h * 0.52)]
    elif pose_name in ("mg_vic_sup_diag_up", "mg_vic_pd_diag_inv"):
        out["waist"] = [fx(cx), up(bb.y + bb.h * 0.48)]
    elif pose_name in ("mg_pd_apex_hold", "mg_pd_drop_1"):
        out["chest_cradle"] = [fx(_band_x_edge(0.24, 0.54, right=True) - 4.0), up(bb.y + bb.h * 0.40)]
    elif pose_name in ("mg_pd_drop_2", "mg_pd_drop_3", "mg_pd_sit_impact", "mg_pd_sit_release"):
        out["thigh_pocket"] = [fx(cx + bb.w * 0.10), up(bb.bottom - max(4.0, bb.h * 0.16))]
    elif pose_name in ("mg_vic_pd_inverted", "mg_vic_pd_drop", "mg_vic_pd_impact"):
        out["waist"] = [fx(cx - bb.w * 0.06), up(bb.y + bb.h * 0.54)]
        out["crown"] = [fx(cx - bb.w * 0.14), up(bb.bottom - 2.0)]
    elif pose_name in ("mg_hb_lunge", "mg_hb_contact"):
        out["forehead"] = [fx(_band_x_edge(0.06, 0.28, right=True) - 1.0), up(bb.y + bb.h * 0.16)]

    # High-damage grapple anatomical anchors (Powerbomb shoulder seat, Spinebuster carry, Neckbreaker hold)
    out["shoulder_seat"] = [fx(cx + bb.w * 0.06), up(bb.y + bb.h * 0.20)]
    out["seat_hips"] = [fx(cx), up(bb.bottom - max(6.0, bb.h * 0.34))]
    out["neck_hold"] = [fx(_band_x_edge(0.16, 0.36, right=True) - 4.0), up(bb.y + bb.h * 0.24)]

    if pose_name in ("hg_pb_apex_stand", "hg_pb_hoist_hi"):
        out["shoulder_seat"] = [fx(cx + bb.w * 0.08), up(bb.y + bb.h * 0.22)]
    elif pose_name in ("hg_vic_pb_seated_apex", "hg_vic_pb_tilt_back"):
        out["seat_hips"] = [fx(cx), up(bb.bottom - max(8.0, bb.h * 0.32))]
    elif pose_name in ("hg_sb_carry", "hg_sb_pivot_1", "hg_sb_turn_34"):
        out["chest_cradle"] = [fx(cx + bb.w * 0.16), up(bb.y + bb.h * 0.42)]
    elif pose_name in ("hg_vic_sb_air", "hg_vic_sb_turn_1"):
        out["waist"] = [fx(cx), up(bb.y + bb.h * 0.56)]
    elif pose_name in ("hg_nb_hold", "hg_nb_pivot", "hg_nb_swing_turn"):
        out["neck_hold"] = [fx(_band_x_edge(0.16, 0.38, right=True) - 4.0), up(bb.y + bb.h * 0.26)]

    # Critical-damage finisher anatomical anchors (Razor's Edge crucifix, Spear torso hit, F5 shoulder carry)
    out["crucifix_grip"] = [fx(cx), up(bb.y + bb.h * 0.16)]
    out["crucifix_under"] = [fx(cx), up(bb.y + bb.h * 0.38)]
    out["shoulder_carry"] = [fx(cx), up(bb.y + bb.h * 0.24)]
    out["belly_mid"] = [fx(cx), up(bb.bottom - max(4.0, bb.h * 0.30))]
    out["spear_shoulder"] = [fx(_band_x_edge(0.18, 0.56, right=True) - 3.0), up(bb.y + bb.h * 0.42)]
    out["midsection"] = [fx(cx - bb.w * 0.06), up(bb.y + bb.h * 0.50)]

    if pose_name in ("cg_re_crucifix_hold", "cg_re_crucifix_flex", "cg_re_hoist_hi"):
        out["crucifix_grip"] = [fx(cx), up(bb.y + bb.h * 0.16)]
    elif pose_name in ("cg_vic_re_arms_open", "cg_vic_re_crucifix_hold", "cg_vic_re_crucifix_settle"):
        out["crucifix_under"] = [fx(cx), up(bb.y + bb.h * 0.42)]
    elif pose_name in ("cg_f5_carry_hold", "cg_f5_carry_settle"):
        out["shoulder_carry"] = [fx(cx), up(bb.y + bb.h * 0.24)]
    elif pose_name in ("cg_vic_f5_carry_horiz", "cg_vic_f5_spin_1"):
        out["belly_mid"] = [fx(cx), up(bb.bottom - max(4.0, bb.h * 0.28))]
    elif pose_name in ("cg_sp_contact_drive", "cg_sp_fall_horiz"):
        out["spear_shoulder"] = [fx(_band_x_edge(0.16, 0.55, right=True) - 2.0), up(bb.y + bb.h * 0.40)]
    elif pose_name in ("cg_vic_sp_fold_back", "cg_vic_sp_lifted"):
        out["midsection"] = [fx(cx - bb.w * 0.08), up(bb.y + bb.h * 0.50)]

    # Pack 01 Bread-and-Butter Basics anatomical anchors (Chop sternum, Lariat collarbone, Snapmare/Arm Drag/Hip Toss grips)
    out["sternum"] = [fx(cx + bb.w * 0.08), up(bb.y + bb.h * 0.34)]
    out["collarbone"] = [fx(cx + bb.w * 0.06), up(bb.y + bb.h * 0.28)]
    out["wrist_grip"] = [fx(_band_x_edge(0.26, 0.56, right=True) - 3.0), up(bb.y + bb.h * 0.44)]
    out["hip_fulcrum"] = [fx(cx + bb.w * 0.10), up(bb.y + bb.h * 0.54)]
    if pose_name in ("snapmare_grab", "snapmare_turn", "snapmare_pull"):
        out["headlock_arm"] = [fx(_band_x_edge(0.20, 0.50, right=True) - 4.0), up(bb.y + bb.h * 0.34)]
    elif pose_name in ("vic_snap_lean", "vic_snap_invert"):
        out["head"] = [fx(_band_x_edge(0.18, 0.52, right=True) - 5.0), up(bb.y + bb.h * 0.36)]
    elif pose_name in ("armdrag_catch", "armdrag_drop", "armdrag_pull"):
        out["wrist_grip"] = [fx(_band_x_edge(0.22, 0.62, right=True) - 3.0), up(bb.y + bb.h * 0.44)]
    elif pose_name in ("hiptoss_enter", "hiptoss_load", "hiptoss_hurl"):
        out["hip_fulcrum"] = [fx(cx + bb.w * 0.12), up(bb.y + bb.h * 0.52)]
        out["wrist_grip"] = [fx(_band_x_edge(0.18, 0.52, right=True) - 3.0), up(bb.y + bb.h * 0.36)]
    elif pose_name in ("vic_hiptoss_load", "vic_hiptoss_apex"):
        out["waist"] = [fx(cx), up(bb.y + bb.h * 0.50)]

    # Pack 02 Running & Rebound anatomical anchors (Running Bulldog headlock_r, Lou Thesz Press torso_straddle)
    out["headlock_r"] = [fx(cx - bb.w * 0.14), up(bb.y + bb.h * 0.36)]
    out["torso_straddle"] = [fx(cx), up(bb.bottom - max(6.0, bb.h * 0.32))]
    if pose_name in ("bdog_grab", "bdog_run_1", "bdog_run_2", "bdog_leap", "bdog_headlock_clinch"):
        out["headlock_r"] = [fx(cx - bb.w * 0.16), up(bb.y + bb.h * 0.38)]
    elif pose_name in ("vic_bdog_bend", "vic_bdog_drag", "vic_bdog_air"):
        out["head"] = [fx(_band_x_edge(0.20, 0.54, right=True) - 4.0), up(bb.y + bb.h * 0.38)]
    elif pose_name in ("thesz_mount", "thesz_punch_l", "thesz_punch_r", "thesz_mount_posture"):
        out["torso_straddle"] = [fx(cx), up(bb.bottom - max(4.0, bb.h * 0.24))]
    elif pose_name in ("vic_thesz_pinned", "vic_thesz_hit_l", "vic_thesz_hit_r", "vic_thesz_cover"):
        out["torso_straddle"] = [fx(cx), up(bb.y + bb.h * 0.42)]

    # Pack 03 Core Classic Grapples & Slams anatomical anchors
    out["waist_scoop"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.50)]
    out["shoulder_r"] = [fx(cx + bb.w * 0.06), up(bb.y + bb.h * 0.24)]
    out["side_waist"] = [fx(cx + bb.w * 0.12), up(bb.y + bb.h * 0.48)]
    out["fireman_carry"] = [fx(cx), up(bb.y + bb.h * 0.22)]
    out["front_facelock"] = [fx(_band_x_edge(0.18, 0.46, right=True) - 4.0), up(bb.y + bb.h * 0.34)]
    out["rear_waistlock"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.48)]
    if pose_name in ("pslam_shoulder_carry", "pslam_strain_hold", "pslam_pivot_turn"):
        out["shoulder_r"] = [fx(cx + bb.w * 0.06), up(bb.y + bb.h * 0.22)]
    elif pose_name in ("samoan_carry_stand", "samoan_step_set"):
        out["fireman_carry"] = [fx(cx), up(bb.y + bb.h * 0.22)]
    elif pose_name in ("atom_knee_cock", "atom_knee_spike"):
        out["knee_top"] = [fx(cx + bb.w * 0.18), up(bb.y + bb.h * 0.56)]

    # Pack 04 Rear Waistlock & Technical Suplexes anatomical anchors
    out["front_bearhug"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.44)]
    out["side_headlock"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.30)]
    out["full_nelson"] = [fx(cx + bb.w * 0.12), up(bb.y + bb.h * 0.28)]
    if pose_name in ("b2b_clasp", "b2b_catch_brace", "b2b_arch"):
        out["front_bearhug"] = [fx(cx + bb.w * 0.16), up(bb.y + bb.h * 0.46)]
    elif pose_name in ("fn_lock", "fn_lift", "fn_shake_strain"):
        out["full_nelson"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.28)]

    # Pack 05 Ground Attacks & Classic Submissions anatomical anchors
    out["throat_leg"] = [fx(cx + bb.w * 0.16), up(bb.bottom - max(4.0, bb.h * 0.22))]
    out["brow_fist"] = [fx(cx + bb.w * 0.14), up(bb.bottom - max(4.0, bb.h * 0.26))]
    out["ankle_hook"] = [fx(cx + bb.w * 0.16), up(bb.y + bb.h * 0.54)]
    out["chin_clasp"] = [fx(cx + bb.w * 0.12), up(bb.y + bb.h * 0.44)]
    out["side_torque"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.34)]
    out["rope_cheat"] = [fx(cx - bb.w * 0.22), up(bb.y + bb.h * 0.36)]
    if pose_name in ("crab_grab", "crab_ankle_cinch", "crab_stepover", "crab_sit_1", "crab_sit_2", "crab_single_leg_var"):
        out["ankle_hook"] = [fx(_band_x_edge(0.32, 0.68, right=True) - 3.0), up(bb.y + bb.h * 0.56)]
    elif pose_name in ("clutch_mount", "clutch_thigh_hook", "clutch_lock", "clutch_pull_1", "clutch_pull_2", "clutch_knee_brace"):
        out["chin_clasp"] = [fx(_band_x_edge(0.24, 0.58, right=True) - 3.0), up(bb.y + bb.h * 0.42)]
    elif pose_name in ("ab_rope_cheat", "ab_ref_glance"):
        out["rope_cheat"] = [fx(_band_x_edge(0.18, 0.50, right=False) + 2.0), up(bb.y + bb.h * 0.36)]

    # Pack 06 Corner Turnbuckle & Top-Rope High-Flying anatomical anchors
    out["buckle_mount"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.42)]
    out["corner_chest"] = [fx(cx + bb.w * 0.18), up(bb.y + bb.h * 0.36)]
    out["top_facelock"] = [fx(_band_x_edge(0.18, 0.46, right=True) - 4.0), up(bb.y + bb.h * 0.30)]
    out["xbody_chest"] = [fx(cx + bb.w * 0.12), up(bb.y + bb.h * 0.44)]
    out["frog_belly"] = [fx(cx), up(bb.bottom - max(4.0, bb.h * 0.24))]
    if pose_name in ("c10_climb", "c10_wind", "c10_punch", "c10_punch_alt", "c10_fist_pump"):
        out["buckle_mount"] = [fx(cx + bb.w * 0.16), up(bb.y + bb.h * 0.40)]
    elif pose_name in ("splex_hoist", "splex_step_up", "splex_lock_top", "splex_arc_1", "splex_arc_2"):
        out["top_facelock"] = [fx(_band_x_edge(0.16, 0.44, right=True) - 4.0), up(bb.y + bb.h * 0.28)]
    elif pose_name in ("frog_impact", "frog_extend", "frog_tuck", "frog_apex_spread"):
        out["frog_belly"] = [fx(cx), up(bb.bottom - max(4.0, bb.h * 0.22))]

    # Pack 07 Heel Dirty Tactics & Tag Team Double Teams anatomical anchors
    out["low_drive"] = [fx(cx + bb.w * 0.16), up(bb.y + bb.h * 0.56)]
    out["eye_rake"] = [fx(_band_x_edge(0.08, 0.34, right=True) - 2.0), up(bb.y + bb.h * 0.22)]
    out["hair_yank"] = [fx(_band_x_edge(0.08, 0.34, right=True) - 3.0), up(bb.y + bb.h * 0.18)]
    out["twin_lariat"] = [fx(_band_x_edge(0.22, 0.52, right=True) - 2.0), up(bb.y + bb.h * 0.34)]
    out["hart_bearhug"] = [fx(cx + bb.w * 0.14), up(bb.y + bb.h * 0.42)]
    if pose_name in ("lblow_strike", "lblow_mule_kick"):
        out["low_drive"] = [fx(_band_x_edge(0.42, 0.74, right=True) - 2.0), up(bb.y + bb.h * 0.54)]
    elif pose_name in ("erake_swipe", "erake_thumb_jab"):
        out["eye_rake"] = [fx(_band_x_edge(0.10, 0.38, right=True) - 1.0), up(bb.y + bb.h * 0.24)]
    elif pose_name in ("hart_bearhug", "hart_bearhug_lift"):
        out["hart_bearhug"] = [fx(cx + bb.w * 0.16), up(bb.y + bb.h * 0.40)]

    # Pack 08 Flagship Finishers & PPV Spectacles anatomical anchors
    out["throat_goozle"] = [fx(_band_x_edge(0.14, 0.40, right=True) - 2.0), up(bb.y + bb.h * 0.24)]
    out["throat_hoist"] = [fx(_band_x_edge(0.02, 0.26, right=True) - 2.0), up(bb.y + bb.h * 0.08)]
    out["throat_drive"] = [fx(_band_x_edge(0.32, 0.68, right=True) - 2.0), up(bb.y + bb.h * 0.46)]
    out["inverted_waist"] = [fx(cx + bb.w * 0.10), up(bb.y + bb.h * 0.44)]
    out["inverted_kneel"] = [fx(cx + bb.w * 0.10), up(bb.bottom - max(6.0, bb.h * 0.24))]
    out["cross_pin"] = [fx(cx + bb.w * 0.18), up(bb.bottom - max(4.0, bb.h * 0.18))]
    out["gut_boot"] = [fx(_band_x_edge(0.42, 0.72, right=True) - 1.0), up(bb.y + bb.h * 0.56)]
    out["jaw_shoulder"] = [fx(cx - bb.w * 0.12), up(bb.y + bb.h * 0.30)]
    out["chin_superkick"] = [fx(_band_x_edge(0.14, 0.44, right=True) - 1.0), up(bb.y + bb.h * 0.24)]
    if pose_name in ("cslam_lift_mid", "cslam_apex"):
        out["throat_hoist"] = [fx(_band_x_edge(0.00, 0.24, right=True) - 2.0), up(bb.y + bb.h * 0.06)]
    elif pose_name in ("tomb_hold_tall", "tomb_jump", "tomb_kneel_impact"):
        out["inverted_waist"] = [fx(cx + bb.w * 0.08), up(bb.y + bb.h * 0.46)]
    elif pose_name in ("stun_pivot_lock", "stun_drop", "stun_sit_impact"):
        out["jaw_shoulder"] = [fx(cx - bb.w * 0.10), up(bb.y + bb.h * 0.34)]
    elif pose_name == "scm_kick_extend":
        out["chin_superkick"] = [fx(_band_x_edge(0.10, 0.40, right=True) - 1.0), up(bb.y + bb.h * 0.22)]

    return out


def _attach_front_grapple_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 18-pose Front Grapple v2 sidecar sheet + native contact anchors without touching CACHE_VERSION=26!"""
    wid = entry["id"]
    sheet_p = os.path.join(assets_dir, f"{wid}_front_grapple_v2.png")
    fg_cache_dir = os.path.join(assets_dir, "cache_32bit", "fg_v2")
    os.makedirs(fg_cache_dir, exist_ok=True)

    # Measure reusable base-pose contact anchors from already-loaded v26 sprites
    anchors: dict[str, dict[str, list[float]]] = {}
    reusable_anchor_keys = (
        "grapple_lock", "scoop_crouch", "slam_drive", "facelock",
        "vic_facelocked", "grapple_headlock_vic", "vic_cradled",
        "vic_overhead_flat", "vic_mat_bounce", "whip_pull", "whip_hurl",
        "down", "getup_elbow", "getup_knee", "getup_push", "getup_rise", "idle",
    )
    for rk in reusable_anchor_keys:
        if rk in w_dict and "R" in w_dict[rk] and w_dict[rk]["R"]:
            spr_r, ax_r = w_dict[rk]["R"][0]
            anchors[rk] = _measure_pose_anchors_native(rk, spr_r, ax_r)

    if os.path.exists(sheet_p):
        sig = {
            "v": FG_V2_CACHE_VERSION,
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(fg_cache_dir, f"fgv2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    fg_anims = _load_single_atlas(fg_cache_dir, meta["data"])
                    for k, val in fg_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            # Match wrestler's exact native idle height & scale (zero wrestler resizing!)
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            # Determine exact scale factor relative to source *_firepro.png idle height
            keep_green = bool(entry.get("preserve_bright_green", False))
            fg_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=3,
                cols_n=6,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
            )
            # Lock uniform scale to upright `fg_cradle_hold` (row 0, col 1) so all 18 cells match exact native wrestler scale!
            ref_spr = fg_grid[0][1]
            sc_final = sc_auto * (float(idle_h_now) / float(max(12, ref_spr.get_height())))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                fg_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=3,
                    cols_n=6,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                )
            fg_anims: dict[str, dict] = {}
            fg_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "fg_vic_bs_descend", "fg_vic_bb_arch", "fg_vic_bb_rolloff",
                "fg_ddt_fall", "fg_ddt_land", "fg_vic_ddt_spike", "fg_vic_ddt_prone_roll",
            }
            for ridx, row_keys in enumerate(FRONT_GRAPPLE_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    spr_q = _quantize_32bit_arcade(fg_grid[ridx][cidx])
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    fg_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    fg_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = fg_anims[pose_name]
            anchors.update(fg_anchors)
            fg_data = _dump_single_atlas(fg_cache_dir, f"atlas_fgv2_{wid}.png", fg_anims)
            with open(meta_p, "w", encoding="utf-8") as fh:
                json.dump({"sig": sig, "data": fg_data, "anchors": fg_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _attach_medium_grapple_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 42-pose Medium-Damage Grapple v2 sidecar sheet + native anchors without touching CACHE_VERSION=26!"""
    wid = entry["id"]
    sheet_p = os.path.join(assets_dir, f"{wid}_medium_grapple_v2.png")
    mg_cache_dir = os.path.join(assets_dir, "cache_32bit", "mg_v2")
    os.makedirs(mg_cache_dir, exist_ok=True)
    anchors = w_dict.get("_fg_anchors")
    if not isinstance(anchors, dict):
        anchors = {}
        w_dict["_fg_anchors"] = anchors

    if os.path.exists(sheet_p):
        sig = {
            "v": MG_V2_CACHE_VERSION,
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(mg_cache_dir, f"mgv2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    mg_anims = _load_single_atlas(mg_cache_dir, meta["data"])
                    for k, val in mg_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            mg_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=7,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
            )
            # Lock uniform native scale to upright `mg_sup_apex` (row 0, col 2) matching wrestler's exact idle_h!
            ref_spr = mg_grid[0][2]
            sc_final = sc_auto * (float(idle_h_now) / float(max(12, ref_spr.get_height())))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                mg_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=7,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                )
            mg_anims: dict[str, dict] = {}
            mg_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "mg_sup_fall_1", "mg_sup_fall_2", "mg_sup_fall_3", "mg_sup_impact", "mg_sup_roll",
                "mg_vic_sup_toeoff", "mg_vic_sup_diag_up", "mg_vic_sup_near_inv", "mg_vic_sup_inverted",
                "mg_vic_sup_desc_1", "mg_vic_sup_desc_2", "mg_vic_sup_desc_3",
                "mg_vic_pd_toeoff", "mg_vic_pd_diag_inv", "mg_vic_pd_inverted", "mg_vic_pd_drop",
                "mg_vic_pd_impact", "mg_vic_pd_tip_away", "mg_vic_pd_roll_out", "mg_vic_pd_back_roll",
            }
            for ridx, row_keys in enumerate(MEDIUM_GRAPPLE_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    spr_q = _quantize_32bit_arcade(mg_grid[ridx][cidx])
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    mg_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    mg_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = mg_anims[pose_name]
            anchors.update(mg_anchors)
            mg_data = _dump_single_atlas(mg_cache_dir, f"atlas_mgv2_{wid}.png", mg_anims)
            with open(meta_p, "w", encoding="utf-8") as fh:
                json.dump({"sig": sig, "data": mg_data, "anchors": mg_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _attach_high_grapple_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 42-pose High-Damage Grapple v2 sidecar sheet + native anchors without touching CACHE_VERSION=26!"""
    wid = entry["id"]
    sheet_p = os.path.join(assets_dir, f"{wid}_high_grapple_v2.png")
    hg_cache_dir = os.path.join(assets_dir, "cache_32bit", "hg_v2")
    os.makedirs(hg_cache_dir, exist_ok=True)
    anchors = w_dict.get("_fg_anchors")
    if not isinstance(anchors, dict):
        anchors = {}
        w_dict["_fg_anchors"] = anchors

    if os.path.exists(sheet_p):
        sig = {
            "v": HG_V2_CACHE_VERSION,
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(hg_cache_dir, f"hgv2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    hg_anims = _load_single_atlas(hg_cache_dir, meta["data"])
                    for k, val in hg_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            hg_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=7,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
            )
            # Lock uniform native scale to upright `hg_pb_apex_stand` (row 0, col 4) matching wrestler's exact idle_h!
            ref_spr = hg_grid[0][4]
            sc_final = sc_auto * (float(idle_h_now) / float(max(12, ref_spr.get_height())))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                hg_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=7,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                )
            hg_anims: dict[str, dict] = {}
            hg_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "hg_vic_pb_curl", "hg_vic_pb_inv_lift", "hg_vic_pb_rot_up",
                "hg_vic_pb_seated_apex", "hg_vic_pb_tilt_back",
                "hg_vic_pb_desc_1", "hg_vic_pb_desc_2", "hg_vic_pb_pre_imp", "hg_vic_pb_impact",
                "hg_vic_sb_air", "hg_vic_sb_turn_1", "hg_vic_sb_turn_2",
                "hg_vic_sb_desc", "hg_vic_sb_pre_imp", "hg_vic_sb_impact",
                "hg_nb_fall_diag", "hg_nb_land_side", "hg_nb_roll_recover",
                "hg_vic_nb_fall_diag", "hg_vic_nb_pre_imp", "hg_vic_nb_impact",
            }
            for ridx, row_keys in enumerate(HIGH_GRAPPLE_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    spr_q = _quantize_32bit_arcade(hg_grid[ridx][cidx])
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    hg_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    hg_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = hg_anims[pose_name]
            anchors.update(hg_anchors)
            hg_data = _dump_single_atlas(hg_cache_dir, f"atlas_hgv2_{wid}.png", hg_anims)
            with open(meta_p, "w", encoding="utf-8") as fh:
                json.dump({"sig": sig, "data": hg_data, "anchors": hg_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _attach_critical_grapple_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 48-pose Critical-Damage Finisher v2 sidecar sheet + native anchors without touching CACHE_VERSION=26!"""
    wid = entry["id"]
    sheet_p = os.path.join(assets_dir, f"{wid}_critical_grapple_v2.png")
    cg_cache_dir = os.path.join(assets_dir, "cache_32bit", "cg_v2")
    os.makedirs(cg_cache_dir, exist_ok=True)
    anchors = w_dict.get("_fg_anchors")
    if not isinstance(anchors, dict):
        anchors = {}
        w_dict["_fg_anchors"] = anchors

    if os.path.exists(sheet_p):
        sig = {
            "v": CG_V2_CACHE_VERSION,
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(cg_cache_dir, f"cgv2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    cg_anims = _load_single_atlas(cg_cache_dir, meta["data"])
                    for k, val in cg_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            cg_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
            )
            # Lock uniform native scale to upright `cg_re_crucifix_hold` (row 0, col 4) matching wrestler's exact idle_h!
            ref_spr = cg_grid[0][4]
            sc_final = sc_auto * (float(idle_h_now) / float(max(12, ref_spr.get_height())))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                cg_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                )
            cg_anims: dict[str, dict] = {}
            cg_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "cg_vic_re_inv_lift", "cg_vic_re_rot_up",
                "cg_vic_re_arms_open", "cg_vic_re_crucifix_hold", "cg_vic_re_crucifix_settle",
                "cg_vic_re_tilt_release", "cg_vic_re_desc_1", "cg_vic_re_pre_imp", "cg_vic_re_impact",
                "cg_sp_contact_drive", "cg_sp_fall_horiz", "cg_sp_impact_low",
                "cg_vic_sp_lifted", "cg_vic_sp_air_back", "cg_vic_sp_pre_imp", "cg_vic_sp_impact",
                "cg_vic_f5_lift_diag", "cg_vic_f5_carry_horiz", "cg_vic_f5_spin_1",
                "cg_vic_f5_release_diag", "cg_vic_f5_desc_1", "cg_vic_f5_pre_imp",
                "cg_vic_f5_impact", "cg_vic_f5_prone",
            }
            for ridx, row_keys in enumerate(CRITICAL_GRAPPLE_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    spr_q = _quantize_32bit_arcade(cg_grid[ridx][cidx])
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    cg_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    cg_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = cg_anims[pose_name]
            anchors.update(cg_anchors)
            cg_data = _dump_single_atlas(cg_cache_dir, f"atlas_cgv2_{wid}.png", cg_anims)
            with open(meta_p, "w", encoding="utf-8") as fh:
                json.dump({"sig": sig, "data": cg_data, "anchors": cg_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _discover_pack01_basics_v2_sheet(assets_dir: str, entry: dict) -> str | None:
    """Locate optional Pack 01 Bread-and-Butter Basics 6x8 (#FF00FF magenta) sidecar sprite sheet."""
    wid = entry["id"]
    cand_id = os.path.join(assets_dir, f"{wid}_pack01_basics_v2.png")
    if os.path.exists(cand_id):
        return cand_id
    sheet_name = entry.get("sheet", "")
    if sheet_name:
        stem = os.path.splitext(sheet_name)[0]
        if stem.endswith("_firepro"):
            stem = stem[:-8]
        cand_stem = os.path.join(assets_dir, f"{stem}_pack01_basics_v2.png")
        if os.path.exists(cand_stem):
            return cand_stem
    return None


def _attach_pack01_basics_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 44-pose Pack 01 Bread-and-Butter Basics sidecar sheet (6x8, #FF00FF magenta key)
    into isolated cache `assets/cache_32bit/p01_v2/` without touching CACHE_VERSION=26!
    """
    wid = entry["id"]
    sheet_p = _discover_pack01_basics_v2_sheet(assets_dir, entry)
    p01_cache_dir = os.path.join(assets_dir, "cache_32bit", "p01_v2")
    anchors = w_dict.get("_fg_anchors")
    if not isinstance(anchors, dict):
        anchors = {}
        w_dict["_fg_anchors"] = anchors

    if sheet_p is not None and os.path.exists(sheet_p):
        os.makedirs(p01_cache_dir, exist_ok=True)
        sig = {
            "v": PACK01_V2_CACHE_VERSION,
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(p01_cache_dir, f"p01v2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    p01_anims = _load_single_atlas(p01_cache_dir, meta["data"])
                    for k, val in p01_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            p01_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
                chroma_key="auto_magenta",
                cell_pad=2,
            )
            # Lock uniform native scale to upright standing reference pose (`chop_windup` R0C0 / `hiptoss_reset` R4C4)
            ref_h = max(p01_grid[0][0].get_height(), p01_grid[4][4].get_height(), 12)
            sc_final = sc_auto * (float(idle_h_now) / float(ref_h))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                p01_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                    chroma_key="auto_magenta",
                    cell_pad=2,
                )
            p01_anims: dict[str, dict] = {}
            p01_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "vic_lariat_whip", "vic_lariat_flip", "vic_lariat_spin",
                "vic_snap_invert", "vic_armdrag_arc", "vic_armdrag_roll",
                "armdrag_pull", "armdrag_kipup",
                "vic_hiptoss_apex", "vic_hiptoss_drop", "vic_hiptoss_impact",
                "vic_hiptoss_slide", "vic_hiptoss_groan",
            }
            for ridx, row_keys in enumerate(PACK01_BASICS_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    if pose_name in PACK01_RESERVED_KEYS:
                        continue
                    cell_surf = p01_grid[ridx][cidx]
                    # Skip blank/unpopulated cells gracefully so partial WIP sheets never inject empty sprites!
                    if cell_surf.get_bounding_rect(min_alpha=128).w <= 4:
                        continue
                    spr_q = _quantize_32bit_arcade(cell_surf)
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    p01_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    p01_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = p01_anims[pose_name]
            if p01_anims:
                anchors.update(p01_anchors)
                p01_data = _dump_single_atlas(p01_cache_dir, f"atlas_p01v2_{wid}.png", p01_anims)
                with open(meta_p, "w", encoding="utf-8") as fh:
                    json.dump({"sig": sig, "data": p01_data, "anchors": p01_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _discover_pack02_running_v2_sheet(assets_dir: str, entry: dict) -> str | None:
    """Locate optional Pack 02 Running, Rebound & Counter Attacks 6x8 (#FF00FF magenta) sidecar sheet."""
    wid = entry["id"]
    cand_id = os.path.join(assets_dir, f"{wid}_pack02_running_v2.png")
    if os.path.exists(cand_id):
        return cand_id
    sheet_name = entry.get("sheet", "")
    if sheet_name:
        stem = os.path.splitext(sheet_name)[0]
        if stem.endswith("_firepro"):
            stem = stem[:-8]
        cand_stem = os.path.join(assets_dir, f"{stem}_pack02_running_v2.png")
        if os.path.exists(cand_stem):
            return cand_stem
    return None


def _attach_pack02_running_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 44-pose Pack 02 Running & Rebound sidecar sheet (6x8, #FF00FF magenta key)
    into isolated cache `assets/cache_32bit/p02_v2/` without touching CACHE_VERSION=26!
    """
    wid = entry["id"]
    sheet_p = _discover_pack02_running_v2_sheet(assets_dir, entry)
    p02_cache_dir = os.path.join(assets_dir, "cache_32bit", "p02_v2")
    anchors = w_dict.get("_fg_anchors")
    if not isinstance(anchors, dict):
        anchors = {}
        w_dict["_fg_anchors"] = anchors

    if sheet_p is not None and os.path.exists(sheet_p):
        os.makedirs(p02_cache_dir, exist_ok=True)
        sig = {
            "v": PACK02_V2_CACHE_VERSION,
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(p02_cache_dir, f"p02v2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    p02_anims = _load_single_atlas(p02_cache_dir, meta["data"])
                    for k, val in p02_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            p02_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
                chroma_key="auto_magenta",
                cell_pad=2,
            )
            # Lock uniform native scale to upright standing reference pose (`bigboot_chamber` R0C0 / `bigboot_land` R0C3)
            ref_h = max(p02_grid[0][0].get_height(), p02_grid[0][3].get_height(), 12)
            sc_final = sc_auto * (float(idle_h_now) / float(ref_h))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                p02_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                    chroma_key="auto_magenta",
                    cell_pad=2,
                )
            p02_anims: dict[str, dict] = {}
            p02_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "vic_boot_flyback", "dk_launch", "dk_extend_1", "dk_extend_2", "dk_apex_hold",
                "dk_land_back", "vic_chest_blast", "vic_dk_crumple", "shblock_rebound_stagger",
                "bdog_leap", "vic_bdog_air", "vic_bdog_faceplant", "vic_bdog_skid",
                "thesz_leap", "vic_thesz_pinned", "vic_thesz_hit_l", "vic_thesz_hit_r", "vic_thesz_cover",
            }
            for ridx, row_keys in enumerate(PACK02_RUNNING_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    if pose_name in PACK02_RESERVED_KEYS:
                        continue
                    cell_surf = p02_grid[ridx][cidx]
                    if cell_surf.get_bounding_rect(min_alpha=128).w <= 4:
                        continue
                    spr_q = _quantize_32bit_arcade(cell_surf)
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    p02_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    p02_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = p02_anims[pose_name]
            if p02_anims:
                anchors.update(p02_anchors)
                p02_data = _dump_single_atlas(p02_cache_dir, f"atlas_p02v2_{wid}.png", p02_anims)
                with open(meta_p, "w", encoding="utf-8") as fh:
                    json.dump({"sig": sig, "data": p02_data, "anchors": p02_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _discover_pack03_grapples_v2_sheet(assets_dir: str, entry: dict) -> str | None:
    """Locate optional Pack 03 Core Classic Grapples & Slams 6x8 (#FF00FF magenta) sidecar sheet."""
    wid = entry["id"]
    cand_id = os.path.join(assets_dir, f"{wid}_pack03_grapples_v2.png")
    if os.path.exists(cand_id):
        return cand_id
    sheet_name = entry.get("sheet", "")
    if sheet_name:
        stem = os.path.splitext(sheet_name)[0]
        if stem.endswith("_firepro"):
            stem = stem[:-8]
        cand_stem = os.path.join(assets_dir, f"{stem}_pack03_grapples_v2.png")
        if os.path.exists(cand_stem):
            return cand_stem
    return None


def _attach_pack03_grapples_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 44-pose Pack 03 Core Classic Grapples sidecar sheet (6x8, #FF00FF magenta key)
    into isolated cache `assets/cache_32bit/p03_v2/` without touching CACHE_VERSION=26!
    """
    wid = entry["id"]
    sheet_p = _discover_pack03_grapples_v2_sheet(assets_dir, entry)
    p03_cache_dir = os.path.join(assets_dir, "cache_32bit", "p03_v2")
    anchors = w_dict.get("_fg_anchors")
    if not isinstance(anchors, dict):
        anchors = {}
        w_dict["_fg_anchors"] = anchors

    if sheet_p is not None and os.path.exists(sheet_p):
        os.makedirs(p03_cache_dir, exist_ok=True)
        sig = {
            "v": PACK03_V2_CACHE_VERSION,
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(p03_cache_dir, f"p03v2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    p03_anims = _load_single_atlas(p03_cache_dir, meta["data"])
                    for k, val in p03_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            p03_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
                chroma_key="auto_magenta",
                cell_pad=2,
            )
            # Lock uniform native scale to upright standing reference poses (`pslam_shoulder_carry` R0C2 / `samoan_carry_stand` R2C1)
            ref_h = max(p03_grid[0][2].get_height(), p03_grid[2][1].get_height(), 12)
            sc_final = sc_auto * (float(idle_h_now) / float(ref_h))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                p03_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                    chroma_key="auto_magenta",
                    cell_pad=2,
                )
            p03_anims: dict[str, dict] = {}
            p03_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "vic_pslam_tuck", "vic_pslam_perched", "vic_pslam_whip_arc", "vic_pslam_mat_crush",
                "vic_swslam_tucked", "vic_swslam_horiz", "vic_swslam_impact",
                "samoan_leap_back", "samoan_bridge_land", "vic_samoan_drape", "vic_samoan_air_arch", "vic_samoan_flatten",
                "snapsup_fast_arch", "snapsup_land_back", "vic_snapsup_shoot", "vic_snapsup_whip_apex", "vic_snapsup_slam",
                "vic_atom_hoisted", "vic_atom_tailbone_hit",
            }
            for ridx, row_keys in enumerate(PACK03_GRAPPLES_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    if pose_name in PACK03_RESERVED_KEYS:
                        continue
                    cell_surf = p03_grid[ridx][cidx]
                    if cell_surf.get_bounding_rect(min_alpha=128).w <= 4:
                        continue
                    spr_q = _quantize_32bit_arcade(cell_surf)
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    p03_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    p03_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = p03_anims[pose_name]
            if p03_anims:
                anchors.update(p03_anchors)
                p03_data = _dump_single_atlas(p03_cache_dir, f"atlas_p03v2_{wid}.png", p03_anims)
                with open(meta_p, "w", encoding="utf-8") as fh:
                    json.dump({"sig": sig, "data": p03_data, "anchors": p03_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _discover_pack04_rear_v2_sheet(assets_dir: str, entry: dict) -> str | None:
    """Locate optional Pack 04 Rear Waistlock & Technical Suplexes 6x8 (#FF00FF magenta) sidecar sheet."""
    wid = entry["id"]
    cand_id = os.path.join(assets_dir, f"{wid}_pack04_rear_v2.png")
    if os.path.exists(cand_id):
        return cand_id
    sheet_name = entry.get("sheet", "")
    if sheet_name:
        stem = os.path.splitext(sheet_name)[0]
        if stem.endswith("_firepro"):
            stem = stem[:-8]
        cand_stem = os.path.join(assets_dir, f"{stem}_pack04_rear_v2.png")
        if os.path.exists(cand_stem):
            return cand_stem
    return None


def _attach_pack04_rear_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 44-pose Pack 04 Rear Waistlock & Technical Suplexes sidecar sheet (6x8, #FF00FF magenta key)
    into isolated cache `assets/cache_32bit/p04_v2/` without touching CACHE_VERSION=26!
    """
    wid = entry["id"]
    sheet_p = _discover_pack04_rear_v2_sheet(assets_dir, entry)
    p04_cache_dir = os.path.join(assets_dir, "cache_32bit", "p04_v2")
    anchors = w_dict.get("_fg_anchors")
    if not isinstance(anchors, dict):
        anchors = {}
        w_dict["_fg_anchors"] = anchors

    if sheet_p is not None and os.path.exists(sheet_p):
        os.makedirs(p04_cache_dir, exist_ok=True)
        sig = {
            "v": PACK04_V2_CACHE_VERSION,
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(p04_cache_dir, f"p04v2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    p04_anims = _load_single_atlas(p04_cache_dir, meta["data"])
                    for k, val in p04_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            p04_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
                chroma_key="auto_magenta",
                cell_pad=2,
            )
            # Lock uniform native scale to upright standing reference poses (`fn_lock` R3C7 / `fn_release` R4C2)
            ref_h = max(p04_grid[3][7].get_height(), p04_grid[4][2].get_height(), 12)
            sc_final = sc_auto * (float(idle_h_now) / float(ref_h))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                p04_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                    chroma_key="auto_magenta",
                    cell_pad=2,
                )
            p04_anims: dict[str, dict] = {}
            p04_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "germ_arch_2", "germ_bridge", "germ_bridge_hold", "germ_release",
                "vic_germ_air_1", "vic_germ_inv", "vic_germ_spike",
                "b2b_release", "b2b_land", "vic_b2b_launch", "vic_b2b_flip", "vic_b2b_impact",
                "bdrop_fall", "bdrop_impact", "vic_bdrop_high", "vic_bdrop_desc", "vic_bdrop_impact",
                "rls_sweep", "rls_leg_trip", "rls_land", "vic_rls_fall", "vic_rls_impact",
                "vic_fn_dangling", "vic_fn_desc", "vic_fn_impact",
            }
            for ridx, row_keys in enumerate(PACK04_REAR_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    if pose_name in PACK04_RESERVED_KEYS:
                        continue
                    cell_surf = p04_grid[ridx][cidx]
                    if cell_surf.get_bounding_rect(min_alpha=128).w <= 4:
                        continue
                    spr_q = _quantize_32bit_arcade(cell_surf)
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    p04_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    p04_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = p04_anims[pose_name]
            if p04_anims:
                anchors.update(p04_anchors)
                p04_data = _dump_single_atlas(p04_cache_dir, f"atlas_p04v2_{wid}.png", p04_anims)
                with open(meta_p, "w", encoding="utf-8") as fh:
                    json.dump({"sig": sig, "data": p04_data, "anchors": p04_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _discover_pack05_ground_v2_sheet(assets_dir: str, entry: dict) -> str | None:
    """Locate optional Pack 05 Ground Attacks & Classic Submissions 6x8 (1024x768) #FF00FF magenta sheet."""
    wid = entry["id"]
    p = os.path.join(assets_dir, f"{wid}_pack05_ground_v2.png")
    return p if os.path.exists(p) else None


def _attach_pack05_ground_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 44-pose Pack 05 Ground Attacks & Classic Submissions v2 sidecar sheet without touching CACHE_VERSION=26!"""
    wid = entry["id"]
    sheet_p = _discover_pack05_ground_v2_sheet(assets_dir, entry)
    p05_cache_dir = os.path.join(assets_dir, "cache_32bit", "p05_v2")
    anchors: dict[str, dict[str, list[float]]] = dict(w_dict.get("_fg_anchors") or {})

    if sheet_p is not None:
        os.makedirs(p05_cache_dir, exist_ok=True)
        sig = {
            "v": PACK05_V2_CACHE_VERSION,
            "sheet": os.path.basename(sheet_p),
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(p05_cache_dir, f"p05v2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    p05_anims = _load_single_atlas(p05_cache_dir, meta["data"])
                    for k, val in p05_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            p05_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
                chroma_key="auto_magenta",
                cell_pad=2,
            )
            # Lock uniform native scale to upright standing reference poses (`fdrop_windup` R0C3 / `ab_enter` R2C6)
            ref_h = max(p05_grid[0][3].get_height(), p05_grid[2][6].get_height(), 12)
            sc_final = sc_auto * (float(idle_h_now) / float(ref_h))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                p05_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                    chroma_key="auto_magenta",
                    cell_pad=2,
                )
            p05_anims: dict[str, dict] = {}
            p05_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "legdrop_jump", "legdrop_apex", "legdrop_land", "legdrop_sit_bounce",
                "fdrop_leap", "fdrop_impact",
                "vic_crab_turn", "vic_crab_prone", "vic_crab_arch_1", "vic_crab_arch_2",
                "vic_crab_crawl", "vic_crab_rope_reach",
                "vic_clutch_lift", "vic_clutch_strain_1", "vic_clutch_strain_2",
                "vic_clutch_escape_surge",
            }
            for ridx, row_keys in enumerate(PACK05_GROUND_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    if pose_name in PACK05_RESERVED_KEYS:
                        continue
                    cell_surf = p05_grid[ridx][cidx]
                    if cell_surf.get_bounding_rect(min_alpha=128).w <= 4:
                        continue
                    spr_q = _quantize_32bit_arcade(cell_surf)
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    p05_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    p05_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = p05_anims[pose_name]
            if p05_anims:
                anchors.update(p05_anchors)
                p05_data = _dump_single_atlas(p05_cache_dir, f"atlas_p05v2_{wid}.png", p05_anims)
                with open(meta_p, "w", encoding="utf-8") as fh:
                    json.dump({"sig": sig, "data": p05_data, "anchors": p05_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _discover_pack06_aerial_v2_sheet(assets_dir: str, entry: dict) -> str | None:
    """Locate optional Pack 06 Corner Turnbuckle & Top-Rope High-Flying 6x8 (1024x768) #FF00FF magenta sheet."""
    wid = entry["id"]
    p = os.path.join(assets_dir, f"{wid}_pack06_aerial_v2.png")
    return p if os.path.exists(p) else None


def _attach_pack06_aerial_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 44-pose Pack 06 Corner & Top-Rope Aerial v2 sidecar sheet without touching CACHE_VERSION=26!"""
    wid = entry["id"]
    sheet_p = _discover_pack06_aerial_v2_sheet(assets_dir, entry)
    p06_cache_dir = os.path.join(assets_dir, "cache_32bit", "p06_v2")
    anchors: dict[str, dict[str, list[float]]] = dict(w_dict.get("_fg_anchors") or {})

    if sheet_p is not None:
        os.makedirs(p06_cache_dir, exist_ok=True)
        sig = {
            "v": PACK06_V2_CACHE_VERSION,
            "sheet": os.path.basename(sheet_p),
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(p06_cache_dir, f"p06v2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    p06_anims = _load_single_atlas(p06_cache_dir, meta["data"])
                    for k, val in p06_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            p06_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
                chroma_key="auto_magenta",
                cell_pad=2,
            )
            # Lock uniform native scale to upright standing reference poses (`splex_hoist` R1C4 / `vic_brace` R3C1)
            ref_h = max(p06_grid[1][4].get_height(), p06_grid[3][1].get_height(), 12)
            sc_final = sc_auto * (float(idle_h_now) / float(ref_h))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                p06_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                    chroma_key="auto_magenta",
                    cell_pad=2,
                )
            p06_anims: dict[str, dict] = {}
            p06_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "csplash_leap", "csplash_impact",
                "splex_arc_1", "splex_arc_2", "splex_impact",
                "vic_splex_inv_1", "vic_splex_inv_2", "vic_splex_impact",
                "xbody_launch", "xbody_soar", "xbody_impact", "xbody_roll_cover",
                "vic_xbody_caught", "vic_xbody_flatten",
                "frog_launch", "frog_tuck", "frog_apex_spread", "frog_extend",
                "frog_impact", "frog_bounce", "vic_frog_flattened",
            }
            for ridx, row_keys in enumerate(PACK06_AERIAL_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    if pose_name in PACK06_RESERVED_KEYS:
                        continue
                    cell_surf = p06_grid[ridx][cidx]
                    if cell_surf.get_bounding_rect(min_alpha=128).w <= 4:
                        continue
                    spr_q = _quantize_32bit_arcade(cell_surf)
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    p06_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    p06_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = p06_anims[pose_name]
            if p06_anims:
                anchors.update(p06_anchors)
                p06_data = _dump_single_atlas(p06_cache_dir, f"atlas_p06v2_{wid}.png", p06_anims)
                with open(meta_p, "w", encoding="utf-8") as fh:
                    json.dump({"sig": sig, "data": p06_data, "anchors": p06_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _discover_pack07_heel_tag_v2_sheet(assets_dir: str, entry: dict) -> str | None:
    """Locate optional Pack 07 Heel Dirty Tactics & Tag Team Double Teams 6x8 (1024x768) #FF00FF magenta sheet."""
    wid = entry["id"]
    p = os.path.join(assets_dir, f"{wid}_pack07_heel_tag_v2.png")
    return p if os.path.exists(p) else None


def _attach_pack07_heel_tag_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 44-pose Pack 07 Heel & Tag Double-Team v2 sidecar sheet without touching CACHE_VERSION=26!"""
    wid = entry["id"]
    sheet_p = _discover_pack07_heel_tag_v2_sheet(assets_dir, entry)
    p07_cache_dir = os.path.join(assets_dir, "cache_32bit", "p07_v2")
    anchors: dict[str, dict[str, list[float]]] = dict(w_dict.get("_fg_anchors") or {})

    if sheet_p is not None:
        os.makedirs(p07_cache_dir, exist_ok=True)
        sig = {
            "v": PACK07_V2_CACHE_VERSION,
            "sheet": os.path.basename(sheet_p),
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(p07_cache_dir, f"p07v2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    p07_anims = _load_single_atlas(p07_cache_dir, meta["data"])
                    for k, val in p07_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            p07_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
                chroma_key="auto_magenta",
                cell_pad=2,
            )
            # Lock uniform native scale to upright standing reference poses (`erake_wind` R0C5 / `hairslam_finish` R1C5)
            ref_h = max(p07_grid[0][5].get_height(), p07_grid[1][5].get_height(), 12)
            sc_final = sc_auto * (float(idle_h_now) / float(ref_h))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                p07_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                    chroma_key="auto_magenta",
                    cell_pad=2,
                )
            p07_anims: dict[str, dict] = {}
            p07_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "vic_lblow_crumple", "vic_hair_arc", "vic_hair_mat_slap",
                "vic_dt_launch", "hart_fly_lariat", "vic_hart_whip_flip", "vic_hart_neck_snap",
            }
            for ridx, row_keys in enumerate(PACK07_HEEL_TAG_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    if pose_name in PACK07_RESERVED_KEYS:
                        continue
                    cell_surf = p07_grid[ridx][cidx]
                    if cell_surf.get_bounding_rect(min_alpha=128).w <= 4:
                        continue
                    spr_q = _quantize_32bit_arcade(cell_surf)
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    p07_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    p07_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = p07_anims[pose_name]
            if p07_anims:
                anchors.update(p07_anchors)
                p07_data = _dump_single_atlas(p07_cache_dir, f"atlas_p07v2_{wid}.png", p07_anims)
                with open(meta_p, "w", encoding="utf-8") as fh:
                    json.dump({"sig": sig, "data": p07_data, "anchors": p07_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def _discover_pack08_finishers_v2_sheet(assets_dir: str, entry: dict) -> str | None:
    """Locate optional Pack 08 Flagship Finishers v2 6x8 #FF00FF magenta sidecar sheet."""
    wid = entry["id"]
    p = os.path.join(assets_dir, f"{wid}_pack08_finishers_v2.png")
    return p if os.path.exists(p) else None


def _attach_pack08_finishers_v2_poses(assets_dir: str, entry: dict, w_dict: dict) -> dict:
    """Load additive 44-pose Pack 08 Flagship Finishers v2 sidecar sheet without touching CACHE_VERSION=26!"""
    wid = entry["id"]
    sheet_p = _discover_pack08_finishers_v2_sheet(assets_dir, entry)
    p08_cache_dir = os.path.join(assets_dir, "cache_32bit", "p08_v2")
    anchors: dict[str, dict[str, list[float]]] = dict(w_dict.get("_fg_anchors") or {})

    if sheet_p is not None:
        os.makedirs(p08_cache_dir, exist_ok=True)
        sig = {
            "v": PACK08_V2_CACHE_VERSION,
            "sheet": os.path.basename(sheet_p),
            "sheet_mtime": round(os.path.getmtime(sheet_p), 2),
            "sheet_size": os.path.getsize(sheet_p),
            "h_cm": int(entry.get("height", 186)),
        }
        meta_p = os.path.join(p08_cache_dir, f"p08v2_{wid}.json")
        loaded_from_cache = False
        if os.path.exists(meta_p):
            try:
                with open(meta_p, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                if meta.get("sig") == sig:
                    p08_anims = _load_single_atlas(p08_cache_dir, meta["data"])
                    for k, val in p08_anims.items():
                        w_dict[k] = val
                    if isinstance(meta.get("anchors"), dict):
                        anchors.update(meta["anchors"])
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            h32 = max(84, min(110, int(round(entry["height"] * 0.50))))
            idle_h_now = w_dict["idle"]["R"][0][0].get_height() if ("idle" in w_dict and w_dict["idle"]["R"]) else h32
            keep_green = bool(entry.get("preserve_bright_green", False))
            p08_grid, sc_auto = _slice_grid_raw(
                sheet_p,
                rows_n=6,
                cols_n=8,
                target_h_32=idle_h_now,
                scale=None,
                fixed_cells=True,
                stabilize_rows=(),
                preserve_bright_green=keep_green,
                chroma_key="auto_magenta",
                cell_pad=2,
            )
            # Lock uniform native scale to upright standing reference poses (`cslam_grab` R0C0 / `tomb_hold_tall` R1C7)
            ref_h = max(p08_grid[0][0].get_height(), p08_grid[1][7].get_height(), 12)
            sc_final = sc_auto * (float(idle_h_now) / float(ref_h))
            if abs(sc_final - sc_auto) / max(1e-4, sc_auto) > 0.03:
                p08_grid, _ = _slice_grid_raw(
                    sheet_p,
                    rows_n=6,
                    cols_n=8,
                    target_h_32=idle_h_now,
                    scale=sc_final,
                    fixed_cells=True,
                    stabilize_rows=(),
                    preserve_bright_green=keep_green,
                    chroma_key="auto_magenta",
                    cell_pad=2,
                )
            p08_anims: dict[str, dict] = {}
            p08_anchors: dict[str, dict[str, list[float]]] = {}
            center_anchored = {
                "vic_cslam_air_1", "vic_cslam_apex", "vic_cslam_desc", "vic_cslam_impact",
                "vic_tomb_flip_1", "vic_tomb_flip_2", "vic_tomb_inverted", "vic_tomb_drop",
                "vic_tomb_spike", "vic_tomb_collapse",
                "stun_drop", "stun_sit_impact", "stun_sit_recoil",
                "vic_stun_launch", "vic_stun_flip", "vic_scm_limp_air",
            }
            for ridx, row_keys in enumerate(PACK08_FINISHERS_V2_SHEET_KEYS):
                for cidx, pose_name in enumerate(row_keys):
                    if pose_name in PACK08_RESERVED_KEYS:
                        continue
                    cell_surf = p08_grid[ridx][cidx]
                    if cell_surf.get_bounding_rect(min_alpha=128).w <= 4:
                        continue
                    spr_q = _quantize_32bit_arcade(cell_surf)
                    sw, sh = spr_q.get_size()
                    ax = (sw // 2) if pose_name in center_anchored else _compute_foot_anchor_x(spr_q)
                    p08_anims[pose_name] = _pair_flips([(spr_q, ax)])
                    p08_anchors[pose_name] = _measure_pose_anchors_native(pose_name, spr_q, ax)
                    w_dict[pose_name] = p08_anims[pose_name]
            if p08_anims:
                anchors.update(p08_anchors)
                p08_data = _dump_single_atlas(p08_cache_dir, f"atlas_p08v2_{wid}.png", p08_anims)
                with open(meta_p, "w", encoding="utf-8") as fh:
                    json.dump({"sig": sig, "data": p08_data, "anchors": p08_anchors}, fh)

    w_dict["_fg_anchors"] = anchors
    return w_dict


def load_single_wrestler_32bit(assets_dir: str, wid: str) -> dict:
    """Lazy-load (or build & cache) ONLY the single requested wrestler's 32-bit sprite atlas (~0.10s cached!)."""
    from roster import ROSTER_BY_ID

    entry = ROSTER_BY_ID[wid]
    cache_dir = os.path.join(assets_dir, "cache_32bit")
    sig = _wrestler_sig(assets_dir, entry)
    meta_path = os.path.join(cache_dir, f"w_{wid}.json")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            if meta.get("sig") == sig:
                loaded = _attach_runtime_grapple_poses(_load_single_atlas(cache_dir, meta["data"]))
                loaded = _attach_front_grapple_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_medium_grapple_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_high_grapple_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_critical_grapple_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_pack01_basics_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_pack02_running_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_pack03_grapples_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_pack04_rear_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_pack05_ground_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_pack06_aerial_v2_poses(assets_dir, entry, loaded)
                loaded = _attach_pack07_heel_tag_v2_poses(assets_dir, entry, loaded)
                return _attach_pack08_finishers_v2_poses(assets_dir, entry, loaded)
        except Exception:
            pass

    w_dict, _ = _build_single_wrestler(assets_dir, entry)
    _attach_runtime_grapple_poses(w_dict)
    data = _dump_single_atlas(cache_dir, f"atlas_w_{wid}.png", w_dict)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({"sig": sig, "data": data}, f)
    w_dict = _attach_front_grapple_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_medium_grapple_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_high_grapple_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_critical_grapple_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_pack01_basics_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_pack02_running_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_pack03_grapples_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_pack04_rear_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_pack05_ground_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_pack06_aerial_v2_poses(assets_dir, entry, w_dict)
    w_dict = _attach_pack07_heel_tag_v2_poses(assets_dir, entry, w_dict)
    return _attach_pack08_finishers_v2_poses(assets_dir, entry, w_dict)


def load_referee_32bit(assets_dir: str) -> dict:
    """Lazy-load (or build & cache) the Zero-Bounce Razor-Sharp 32-bit Referee atlas!"""
    cache_dir = os.path.join(assets_dir, "cache_32bit")
    ref_path = os.path.join(assets_dir, "referee_firepro.png")
    sig = {
        "v": CACHE_VERSION,
        "ref_poses": 12,
        "referee_firepro.png": round(os.path.getmtime(ref_path), 2) if os.path.exists(ref_path) else 0,
    }
    meta_path = os.path.join(cache_dir, "ref.json")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            if meta.get("sig") == sig:
                return _load_single_atlas(cache_dir, meta["data"])
        except Exception:
            pass

    ref_h = 84
    ref_raw, _ = _slice_3x5_raw(ref_path, target_h_32=ref_h, stabilize_rows=(0,))
    rr0, rr1, rr2 = ref_raw[0], ref_raw[1], ref_raw[2]
    r_idle = _normalize_exact_height(rr0[0], ref_h)
    r_w1 = _finalize(_normalize_exact_height(rr0[1], ref_h), waist_anchor=True)
    r_w2 = _finalize(_normalize_exact_height(rr0[2], ref_h), waist_anchor=True)
    r_w3 = _finalize(_normalize_exact_height(rr0[3], ref_h), waist_anchor=True)
    r_run1 = _finalize(_normalize_exact_height(rr0[4], ref_h), waist_anchor=True)
    r_run2 = _finalize(_normalize_exact_height(rr1[0], ref_h), waist_anchor=True)

    ref_anims = {
        "idle": _pair_flips([_finalize(r_idle, waist_anchor=True), _make_torso_lean_32bit(r_idle, lean_px=1.0, crouch_sy=1.0, waist_anchor=True)]),
        "walk": _pair_flips([r_w1, r_w2, r_w3, r_w2]),
        "run": _pair_flips([r_run1, r_run2]),
        "kneel": _pair_flips([_finalize(rr1[1], waist_anchor=True)]),
        "slap_up": _pair_flips([_finalize(rr1[2], waist_anchor=True)]),
        "slap_down": _pair_flips([_finalize(rr1[3], waist_anchor=True)]),
        "bell": _pair_flips([_finalize(rr1[4], waist_anchor=True)]),
        "rope_break": _pair_flips([_finalize(rr2[0], waist_anchor=True)]),
        "sub_check": _pair_flips([_finalize(rr2[1], waist_anchor=True)]),
        "count_out": _pair_flips([_finalize(rr2[2], waist_anchor=True)]),
        "victory": _pair_flips([_finalize(rr2[3], waist_anchor=True)]),
        "hit": _pair_flips([_finalize(rr2[4], waist_anchor=True)]),
    }
    data = _dump_single_atlas(cache_dir, "atlas_ref.png", ref_anims)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({"sig": sig, "data": data}, f)
    return ref_anims


def load_paired_32bit(assets_dir: str, id1: str, id2: str) -> dict:
    """Lazy-load paired move sheets ONLY when Bret vs Owen is selected (~0.02s cached!)."""
    if {id1, id2} != {"bret", "owen"}:
        return {}
    cache_dir = os.path.join(assets_dir, "cache_32bit")
    bo_p = os.path.join(assets_dir, "moves_bret_to_owen.png")
    ob_p = os.path.join(assets_dir, "moves_owen_to_bret.png")
    sig = {
        "v": CACHE_VERSION,
        "bo": round(os.path.getmtime(bo_p), 2) if os.path.exists(bo_p) else 0,
        "ob": round(os.path.getmtime(ob_p), 2) if os.path.exists(ob_p) else 0,
    }
    meta_path = os.path.join(cache_dir, "paired_bret_owen.json")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            if meta.get("sig") == sig:
                return {
                    ("bret", "owen"): _load_single_atlas(cache_dir, meta["bo"]),
                    ("owen", "bret"): _load_single_atlas(cache_dir, meta["ob"]),
                }
        except Exception:
            pass

    from roster import ROSTER_BY_ID
    _, sc_b = _slice_3x5_raw(os.path.join(assets_dir, ROSTER_BY_ID["bret"]["sheet"]), target_h_32=92, stabilize_rows=(0, 1))
    _, sc_o = _slice_3x5_raw(os.path.join(assets_dir, ROSTER_BY_ID["owen"]["sheet"]), target_h_32=90, stabilize_rows=(0, 1))
    avg_scale = (sc_b + sc_o) * 0.5 * 1.04
    bo_raw, _ = _slice_3x5_raw(bo_p, target_h_32=94, scale=avg_scale, fixed_cells=True)
    ob_raw, _ = _slice_3x5_raw(ob_p, target_h_32=94, scale=avg_scale, fixed_cells=True)

    def map_paired(grid_raw) -> dict:
        r0 = [_finalize(s) for s in grid_raw[0]]
        r1 = [_finalize(s) for s in grid_raw[1]]
        r2 = [_finalize(s) for s in grid_raw[2]]
        return {
            "LOCKUP": _pair_flips([r1[0], r0[0]]),
            "BODY SLAM": _pair_flips([r0[0], r0[1], r0[2], r0[3], r0[4]]),
            "SUPLEX": _pair_flips([r1[0], r1[1], r1[2], r1[3], r1[4]]),
            "BACK DROP": _pair_flips([r2[0], r2[1], r2[2]]),
            "PIN": _pair_flips([r2[3]]),
            "HAIR PULL": _pair_flips([r2[4]]),
        }

    bo_anims = map_paired(bo_raw)
    ob_anims = map_paired(ob_raw)
    bo_d = _dump_single_atlas(cache_dir, "atlas_p_bret__owen.png", bo_anims)
    ob_d = _dump_single_atlas(cache_dir, "atlas_p_owen__bret.png", ob_anims)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({"sig": sig, "bo": bo_d, "ob": ob_d}, f)
    return {("bret", "owen"): bo_anims, ("owen", "bret"): ob_anims}


def load_all_32bit_sprites(assets_dir: str) -> tuple[dict, dict, dict]:
    """Load (or build & cache) all 24 Legends + paired sheets + Referee via fast per-asset atlases."""
    from roster import ROSTER

    solo_anims = {entry["id"]: load_single_wrestler_32bit(assets_dir, entry["id"]) for entry in ROSTER}
    paired_anims = load_paired_32bit(assets_dir, "bret", "owen")
    ref_anims = load_referee_32bit(assets_dir)
    return solo_anims, paired_anims, ref_anims
