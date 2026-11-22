"""Doğal İngilizce oyuncu konuşmaları (fallback_pool'daki yapay "en" satırlarının yerine geçer).

Kural: gerçek CS2 sesli iletişimi gibi — kısa, kasılmış, argo, gereksiz "boys!" yok;
Türkçe sürümdeki absürt mizah korunur. Yer tutucular aynı kalır: {loc} {victim} {name} {hp} {us} {them} {money}.
"""

EN_POOL_OVERRIDES = {
    "SELF_KILL_POOL": [
        "{victim}'s down. One less.",
        "Got {victim}. Go, go.",
        "{victim} dead, we're up one.",
        "Tapped him. Swing with me.",
        "One down, {victim}. Stay on your angles.",
        "Killed {victim}, don't overpeek now.",
        "Entry's done, get in here.",
        "{victim}'s gone. Keep it rolling.",
        "Sent {victim} back to the lobby, express shipping.",
        "Honestly no idea how that hit. Taking it.",
        "Folded {victim} like a lawn chair.",
        "{victim} is now a spectator. Respectfully.",
        "Got him. Mom, get the camera.",
        "That's one. My crosshair's doing taxes today.",
    ],
    "HEADSHOT_POOL": [
        "Head. {victim} at {loc}.",
        "One tap on {victim}. Didn't even blink.",
        "Clicked {victim}'s head, sit down.",
        "Dinked {victim}, that's a free one.",
    ],
    "TRIPLE_KILL_POOL": [
        "Three down at {loc}, site's open.",
        "That's three. Somebody check if I'm cheating.",
        "Triple. Hands are actually working today.",
    ],
    "QUAD_KILL_POOL": [
        "Four. Last guy's mine, nobody touch him.",
        "Quad at {loc}. Leave him, leave him!",
        "That's four, where's the last one?",
    ],
    "ACE_POOL": [
        "ACE! Somebody clip that!",
        "That's the ace. I'm shaking.",
        "Whole team at {loc}. Ace. Unreal.",
        "Ace. I'm framing this round.",
    ],
    "DEATH_EVENT_POOL": [
        "Dead at {loc}, he's right there.",
        "I'm dead, {loc}. Trade it.",
        "Died {loc}, don't peek it dry.",
        "Bro sent me to the shadow realm. {loc}.",
        "Mouse flew off the desk. Dead at {loc}.",
        "He dodged like he's in the Matrix. Unreal.",
        "Got deleted at {loc}, he's holding tight.",
        "A chicken would've hit that. I'm dead.",
        "He hit me from orbit. Watch {loc}.",
    ],
    "FIRST_BLOOD_US_POOL": [
        "First pick's ours, play the man up.",
        "We got the opener at {loc}. Don't give it back.",
        "Five v four, slow it down.",
        "Opening kill, nice. Use it.",
    ],
    "FIRST_BLOOD_THEM_POOL": [
        "Lost the opener at {loc}, don't chase it.",
        "They got first pick, play for trades.",
        "Down one early, nobody solo peek.",
    ],
    "CLUTCH_POOL": [
        "{name}, it's you. Breathe. We're quiet.",
        "{name}, you got time. One at a time.",
        "Comms off for {name}. You got this.",
        "{name}, play the clock, don't rush it.",
        "{name}, no pressure, but my rank depends on this.",
    ],
    "TEAMMATE_PRAISE_POOL": [
        "Nice one {name}.",
        "Huge trade {name}.",
        "{name} with the pick, let's go.",
        "Clean {name}, love it.",
        "{name}, that was disgusting. Good disgusting.",
        "Big {name}. Close it out.",
    ],
    "CRITICAL_HP_POOL": [
        "I'm {hp} HP at {loc}, I'm lit.",
        "{hp} HP. A strong breeze kills me.",
        "One shot, {hp} HP. Play around me.",
        "I'm lit at {loc}, don't count on me.",
        "{hp} HP, I'm basically a ghost.",
    ],
    "DAMAGE_TAKEN_POOL": [
        "Took damage at {loc}, he's close.",
        "I'm {hp}, he's around {loc}.",
        "Tagged at {loc}, careful.",
        "Hit me for a ton at {loc}.",
        "Ow. {hp} left, {loc}.",
        "He's spraying from {loc}.",
    ],
    "BURNING_POOL": [
        "Molly at {loc}, I'm cooking.",
        "I'm on fire. Literally.",
        "Molly down {loc}, can't hold it.",
        "Smells like barbecue at {loc}.",
        "Getting burned out of {loc}.",
    ],
    "FLASHED_POOL": [
        "I'm blind, {loc}!",
        "Flashed, flashed, cover me.",
        "Can't see, they're pushing {loc}.",
        "Full blind. Pray for me.",
        "Flashed at {loc}, someone swing.",
    ],
    "MAN_ADVANTAGE_T_POOL": [
        "{us} v {them}. Group up and plant.",
        "We're up {us} v {them}, no hero peeks.",
        "Man up. Take it slow, take the site.",
    ],
    "MAN_ADVANTAGE_CT_POOL": [
        "{us} v {them}, let them come to us.",
        "We're up. Don't push, play the clock.",
        "{us} v {them}, hold your crossfires.",
    ],
    "MAN_DISADVANTAGE_T_POOL": [
        "{us} v {them}. Stack one site or save.",
        "Down {us} v {them}, hit together or not at all.",
        "We're down, make every duel a trade.",
    ],
    "MAN_DISADVANTAGE_CT_POOL": [
        "{us} v {them}, play retake or save.",
        "Down a few, stick together.",
        "{us} v {them}. Exit frags if it goes bad.",
    ],
    "BOMB_DROPPED_POOL": [
        "Bomb's down {loc}. Watch it.",
        "They dropped it at {loc}, hold it.",
        "C4 on the floor {loc}, nobody picks that up.",
    ],
    "BOMB_DEFUSING_T_POOL": [
        "He's on the bomb at {loc}! Swing!",
        "Defuse sound, {loc}, go now!",
        "He's tapping it, peek!",
    ],
    "BOMB_DEFUSING_CT_POOL": [
        "I'm on the stick, cover me.",
        "Defusing at {loc}, watch my back.",
        "On the bomb. Anyone peeks, trade it.",
    ],
    "BOMB_PLANTED_POOL": {
        "ct": [
            "Bomb's down {loc}. Group for retake.",
            "Planted {loc}, wait for everyone.",
            "Bomb {loc}, let's retake with utility.",
        ],
        "t": [
            "Planted {loc}. Play post-plant.",
            "Bomb's down {loc}, play time.",
            "It's in. Hold your crosses, play the clock.",
        ],
    },
    "BOMB_DEFUSED_POOL": {
        "ct": [
            "Defused. Nice.",
            "Got the defuse, clean.",
        ],
        "t": [
            "They got the defuse. Reset.",
            "Unlucky. Next one.",
        ],
    },
    "ROUND_WIN_POOL": [
        "Nice round.",
        "Ez. Next.",
        "That's how we do it.",
        "Clean. Keep it going.",
        "We take those.",
    ],
    "ROUND_LOSS_POOL": [
        "Nt. Next one.",
        "Unlucky, reset.",
        "All good, still a game.",
        "Nt guys, save if you need to.",
    ],
    "ROUND_START_ECO_POOL": [
        "We're broke, {money} bucks. Full eco.",
        "Save this one, full buy next.",
        "Eco. Grab a pistol and look for a rifle.",
        "Full save, don't buy anything stupid.",
        "Eco round. Stack a site, steal a gun.",
        "We're poor. Like, really poor. Save.",
        "Eco, play for picks and exits.",
        "Save it, we want rifles and nades next round.",
    ],
    "ROUND_START_BUY_POOL": [
        "Full buy. Nades and armor, everyone.",
        "We're rich. Don't waste it on a dry peek.",
        "Full buy, let's do this clean.",
        "Buy full util, we execute together.",
        "Guns up. Slow and smart.",
        "Kits for CTs, nades for everyone.",
        "Full buy, set crossfires and trade.",
        "We've got the guns. Play like it.",
    ],
    "ROUND_START_FORCE_POOL": [
        "Force buy. Armor and SMGs.",
        "We're forcing, hit fast.",
        "Force it. Get close, get heads.",
        "Force round, catch them off guard.",
        "All in on this one, trade everything.",
        "Force. Steal an AWP and we're rich.",
    ],
    "ROUND_START_PISTOL_POOL": [
        "Pistol round. Armor and heads.",
        "Pistol, stick together for trades.",
        "Win this pistol and we're set.",
        "Pistols, don't solo anything.",
        "Pistol round, aim for heads, not feet.",
        "Let's take this pistol, play tight.",
        "Pistol. Armor's king, play close angles.",
    ],
    "ROUND_START_POOL": [
        "I'm holding {loc}.",
        "Default. I've got {loc}.",
        "Slow round, wait for info.",
        "Util first, then we go.",
        "Play patient, let them mess up.",
        "Good luck, hold your crosses.",
    ],
    "GENERIC_CT_POOL": [
        "I'm on {loc}, call everything.",
        "Hold your angles, rotate on info.",
        "Nobody peek early, let them come.",
        "Save util for the retake.",
        "Play crossfires, trade each other.",
        "I've got {loc}, watch my flank.",
        "Default setup, stay alive.",
        "If you hear them, call it fast.",
    ],
    "GENERIC_T_POOL": [
        "Default, play for picks.",
        "Let's get map control first.",
        "Group up, hit together.",
        "Don't run in alone, trade.",
        "Smoke it off, then we go.",
        "Fake one, hit the other.",
        "Slow round, wait for a pick.",
        "Flash me in, I'll entry.",
    ],
    "COMBAT_FOOTSTEP_POOL": [
        "Contact {loc}!",
        "Steps at {loc}.",
        "They're pushing {loc}.",
        "Multiple {loc}, need help.",
        "Heard one {loc}.",
        "Heavy {loc}, rotate.",
    ],
    "COMBAT_FOOTSTEP_FALLBACKS": [
        "Contact {loc}!",
        "Steps at {loc}.",
        "They're pushing {loc}.",
        "Multiple {loc}, need help.",
        "Heard one {loc}.",
        "Heavy {loc}, rotate.",
    ],
}

# auto_tracker.trigger_tactical_info havuzları
EN_TACTICAL = {
    "rotate": [
        "They're hitting {loc}, rotate!",
        "Full execute {loc}, need help now.",
        "At least three {loc}, come over.",
        "Util flying into {loc}, rotate fast.",
        "{loc} is getting stacked, help.",
        "Everyone's {loc}, drop your spot and come.",
    ],
    "clear": [
        "{loc}'s clear.",
        "Nothing at {loc}, they're elsewhere.",
        "{loc} is dead quiet. Suspicious, but clear.",
        "Checked {loc}, empty.",
        "{loc} clear, I can rotate.",
        "Nobody {loc}, watch the other side.",
    ],
    "status": [
        "I'm {loc}, {hp} HP.",
        "Holding {loc}, {hp} HP.",
        "{loc}, {hp} HP. Got this angle.",
        "On {loc} with {hp}. Flash if you need me.",
        "I've got {loc}, {hp} HP left.",
        "{hp} HP, holding {loc}.",
    ],
    "eco": [
        "I've got {money}, let's save.",
        "Only {money}, eco with me.",
        "{money} bucks. Don't force, save.",
        "I'm on {money}, full buy next round.",
        "Save this one, I've got {money}.",
        "{money}. We're poor, let's be poor together.",
    ],
    "bomb": [
        "Bomb's {bomb_loc}.",
        "C4 {bomb_loc}, play around it.",
        "Bomb info: {bomb_loc}.",
        "They've got the bomb {bomb_loc}.",
        "Bomb {bomb_loc}, save util for post-plant.",
        "It's {bomb_loc}. Crossfire it.",
    ],
    "rush": [
        "Rush {loc}, don't stop.",
        "Go {loc}, flash and swing.",
        "Fast {loc}, trade the entry.",
        "Everyone {loc} now, full send.",
    ],
    "hold": [
        "Nobody peek. Hold {loc}.",
        "Play passive, let them come.",
        "Sit on {loc}, wait for it.",
        "Hold your angles, we play time.",
    ],
}

SOUNDBOARD_EN = {
    "call_1": ["Group up, we hit together.", "Go on my flash, trade the entry.", "Fast, don't stop in the choke.", "All in, let's take it."],
    "call_2": ["Eco. Save for next round.", "Don't force, keep two grand.", "Pistols only, stack and pray."],
    "call_3": ["Nice shot.", "That was clean.", "Big frag, love it."],
    "call_4": ["Behind you!", "Flank, watch your back!", "Someone's creeping behind you."],
    "call_5": ["GG, well played.", "GG all, that was fun."],
    "call_6": ["Where are they? Call it.", "Anyone got info?"],
    "call_7": ["Rotate, they're hitting here!", "Drop it and come help."],
    "call_8": ["Flashing now, go!", "Smoke's up, swing!"],
}

EN_RADAR_TAILS = [
    "radar looks like ketchup", "I can smell them", "send help", "they brought friends",
    "lock the doors", "map's blushing", "this is fine",
]


def apply(fp_module) -> int:
    """fallback_pool içindeki havuzların 'en' listelerini değiştirir. Değişen havuz sayısını döndürür."""
    n = 0
    for name, lines in EN_POOL_OVERRIDES.items():
        pool = getattr(fp_module, name, None)
        if not isinstance(pool, dict):
            continue
        if isinstance(lines, dict):  # takım bazlı (ct / t)
            for team, team_lines in lines.items():
                sub = pool.get(team)
                if isinstance(sub, dict):
                    sub["en"] = list(team_lines)
            if "en" in pool:
                pool["en"] = [l for tl in lines.values() for l in tl]
        else:
            pool["en"] = list(lines)
        n += 1
    return n
