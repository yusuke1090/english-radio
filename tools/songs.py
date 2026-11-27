#!/usr/bin/env python3
"""English Radio の曲の一覧と、それを ACE-Step 1.5（このPCの GPU で動く作曲モデル）で作る道具。

曲は audio/songs/<名前>.flac にできる。歌のある曲は、声の後ろで流す用に歌なしの版（<名前>-inst.flac）も作る。
台本の [music 名前 秒] と [bgm 名前] はここの名前を使う。

  ~/.local/share/ace-step-1.5/.venv/bin/python tools/songs.py            # まだない曲を全部作る
  （重いので、tools/songs.sh で優先度を下げ、メモリを5GBまでにして動かす）
  ~/.local/share/ace-step-1.5/.venv/bin/python tools/songs.py open-road  # この曲を作り直す
  ~/.local/share/ace-step-1.5/.venv/bin/python tools/songs.py --check    # できた曲がどう聞こえるかを書き出す
"""
import os
import shutil
import sys
import zlib
from pathlib import Path

import light

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "audio" / "songs"
ACE = Path.home() / ".local/share/ace-step-1.5"
# turbo は速いが説明どおりにならず電子音になりやすかったので、説明に忠実な sft を使う
MODEL = os.environ.get("ACE_MODEL", "acestep-v15-sft")
THINK = os.environ.get("ACE_THINK", "1" if "turbo" in MODEL else "0") == "1"  # LM で曲の設計図を作るか

# 全部の曲に足す言葉。生楽器の音にする（「no synthesizers」のような打ち消しは逆に電子音を呼ぶので書かない）
REAL = "organic acoustic sound, real musicians playing together in a studio, live room recording, natural dynamics"


def S(caption, bpm, seconds, lyrics=None, key="", take=0):
    """take: 気に入らない曲は数字を変えて作り直す（別のテイクになる）"""
    return dict(caption=caption, bpm=bpm, seconds=seconds, lyrics=lyrics, key=key, take=take)


SONGS = {
    # ---------------------------------------------------------------- 1〜3 地図の謎
    "mapmaker": S("playful English mystery theme, pizzicato string quartet, clarinet, bassoon, harpsichord, light timpani, curious and sneaky, instrumental", 96, 70),
    "village-folk": S("gentle English folk, fingerpicked steel-string acoustic guitar, fiddle, upright bass, soft tambourine, pastoral countryside, warm, instrumental", 92, 160),
    "detective-jazz": S("1950s film noir jazz combo, walking upright bass, brushed snare drum, muted trumpet solo, soft acoustic piano, slow and smoky, instrumental", 92, 160),
    "tension-cello": S("slow suspense underscore, solo cello, low strings, sparse felt piano, quiet tense pulse, cinematic, instrumental", 70, 160),
    "old-waltz": S("nostalgic English waltz in 3/4, accordion, acoustic guitar, violin, upright bass, old tea room, bittersweet, instrumental", 90, 150, key="F major"),
    "rain-piano": S("solo acoustic grand piano, classical, slow, gentle and reflective, instrumental", 72, 160),
    "hollow-end": S("English folk ballad, gentle female vocal, fingerpicked acoustic guitar, cello, soft fiddle, wistful and tender, storytelling", 80, 170, """[Verse]
There's a lane that runs up by the river
Past the mill and the old stone wall
Five little houses, a chapel, a bridge
And a name you won't find there at all

[Chorus]
Hollow End, Hollow End
Drawn in ink by a hand that was kind
They can take all the fields, let the water rise
You're still on the map in my mind

[Verse]
Mary sat on the bridge in the summer
Swinging her feet in the cold
Edwin was drawing the hills from the gate
On the back of a calendar, old

[Chorus]
Hollow End, Hollow End
Drawn in ink by a hand that was kind
They can take all the fields, let the water rise
You're still on the map in my mind

[Bridge]
And when the dry summer comes
And the water goes down
You can walk where we walked
In our long-sunken town

[Chorus]
Hollow End, Hollow End
Thirty-one names written down
They can take all the fields, let the water rise
You're still here, you're still found"""),

    # ---------------------------------------------------------------- 4 Drive Time
    "drive-theme": S("upbeat pop rock band jingle, crunchy electric guitar riff, bass guitar, live rock drums, hand claps, Hammond organ, instrumental", 122, 45),
    "drive-bed": S("relaxed acoustic folk pop, strummed acoustic guitar, electric bass, live drum kit with brushes, warm and easy, instrumental", 100, 160),
    "open-road": S("1970s classic rock, powerful male rock vocal, two electric guitars, Hammond organ, bass guitar, big live drums, driving and anthemic, guitar solo", 126, 170, """[Verse]
Got a full tank of gas and a sky full of nothing
Radio humming a song from before
Left the city behind in the mirror this morning
Don't know where I'm going but I know what for

[Chorus]
On the open road, on the open road
Every mile is a story that nobody told
Turn it up loud, let the engine sing
On the open road I don't need a thing

[Verse]
Diner at noon with a waitress called Sally
Pie in the window and rain on the hill
Desert by night and a moon in the valley
Some things you chase and some things just stand still

[Chorus]
On the open road, on the open road
Every mile is a story that nobody told
Turn it up loud, let the engine sing
On the open road I don't need a thing

[Guitar Solo]

[Chorus]
On the open road, on the open road
Every mile is a story that nobody told
Turn it up loud, let the engine sing
On the open road I don't need a thing"""),
    "sunday-piano": S("intimate piano ballad, warm female vocal, grand piano, soft string section, gentle and hopeful, singer-songwriter", 76, 170, """[Verse]
Coffee on the table and the window open wide
Nowhere that I have to be, nobody at my side
The light comes in so slowly, like it knows the way
And I've got all the time in the world today

[Chorus]
Sunday light, Sunday light
Stay a little longer, make the morning right
Every week goes running, every day's a fight
But I can breathe in Sunday light

[Verse]
Somebody's playing piano in the flat across the hall
The same old song they always play, I never mind at all
The kettle starts to whistle and the city's still asleep
And this is just the kind of quiet I can keep

[Chorus]
Sunday light, Sunday light
Stay a little longer, make the morning right
Every week goes running, every day's a fight
But I can breathe in Sunday light

[Bridge]
Monday's coming, I can hear it on the stair
But for now there's only sunshine in my hair

[Chorus]
Sunday light, Sunday light
Stay a little longer, make the morning right"""),
    "backbeat": S("1970s funk soul, energetic male soul vocal, slap bass guitar, tight horn section with trumpet and saxophone, wah-wah electric guitar, clavinet, funky live drums, party groove", 108, 170, """[Verse]
Monday got me working, Tuesday got me down
Wednesday took my money all around the town
Thursday's getting closer, I can feel the heat
Friday night is calling, gotta move my feet

[Chorus]
Give me that backbeat, backbeat
Thump on the bass and a snap on the street
Give me that backbeat, backbeat
Everybody moving when the rhythm's complete

[Verse]
Horns are getting louder, drummer's on the one
Bass man slaps the strings until the work is done
Grandma's in the corner and she's moving too
There's nothing in the world a good groove can't do

[Chorus]
Give me that backbeat, backbeat
Thump on the bass and a snap on the street
Give me that backbeat, backbeat
Everybody moving when the rhythm's complete

[Bridge]
Hit it, horns
Bring it down
Now bring it up

[Chorus]
Give me that backbeat, backbeat
Everybody moving when the rhythm's complete"""),
    "delta-rain": S("Delta blues, raspy soulful male vocal, slide acoustic guitar with bottleneck, blues harmonica, foot stomp, raw and lonely, 12-bar blues", 78, 170, """[Verse]
Woke up this morning, rain falling on my door
Woke up this morning, rain falling on my door
My baby took the night train, don't live here anymore

[Verse]
Got a old guitar and a bottle, and a long, long way to go
Got a old guitar and a bottle, and a long, long way to go
Gonna follow that river, down where the cotton grow

[Harmonica Solo]

[Verse]
Rain on the Delta, rain on the levee wall
Rain on the Delta, rain on the levee wall
If the sun don't shine tomorrow, I won't mind at all

[Verse]
So play it slow, brother, let that slide guitar cry
Play it slow, brother, let that slide guitar cry
Every song is a river, and the river never dry"""),
    "kitchen-table": S("bluegrass folk, male and female harmony vocals, banjo, fiddle, mandolin, upright bass, acoustic guitar, warm and joyful, front porch", 112, 170, """[Verse]
There's a crack in the wood where my grandpa sat down
And a burn from the pan when the cornbread turned brown
There's a name carved in pencil, my brother's, age nine
Every scratch on that table's a story of mine

[Chorus]
So pull up a chair at the kitchen table
Everybody's welcome as long as they're able
There's coffee on the stove and a fiddle on the wall
And the kitchen table's got room for us all

[Verse]
Mama sang harmony, Daddy played banjo
Sister would dance in her socks on the floor
Neighbors came over when they heard us through the window
Somebody always came knocking for more

[Chorus]
So pull up a chair at the kitchen table
Everybody's welcome as long as they're able
There's coffee on the stove and a fiddle on the wall
And the kitchen table's got room for us all

[Instrumental]

[Chorus]
So pull up a chair at the kitchen table
And the kitchen table's got room for us all"""),
    "city-lights": S("1950s swing jazz, smooth female jazz vocal, upright bass, brushed drums, piano, tenor saxophone solo, elegant night club", 132, 170, """[Verse]
The sun has gone to bed behind the river
The taxis start to whistle down the street
The windows light up one by one like candles
And all the city's tapping out a beat

[Chorus]
City lights, city lights
Shining on the boulevard tonight
Every corner's got a song
So come on, darling, come along
Underneath the city lights

[Verse]
The saxophone is calling from the corner
The dancers spin like leaves upon the floor
I don't know where this evening wants to take me
But I know that I've been waiting here before

[Saxophone Solo]

[Chorus]
City lights, city lights
Shining on the boulevard tonight
Every corner's got a song
So come on, darling, come along
Underneath the city lights"""),

    # ---------------------------------------------------------------- 5 セレンゲティ
    "serengeti": S("epic orchestral film score, full symphony orchestra, sweeping violins and cellos, French horns, timpani rolls, African hand drums, majestic, instrumental", 84, 120),
    "savanna-dawn": S("peaceful dawn, solo wooden flute, kalimba, soft strings, gentle hand percussion, warm sunrise over the savanna, instrumental", 76, 160),
    "river-crossing": S("tense orchestral film score recorded by a live symphony orchestra in a concert hall, timpani, taiko drums, low brass, fast staccato strings, instrumental", 120, 150, take=1),
    "plains-guitar": S("acoustic guitar and wooden marimba duo, light djembe and shaker, warm and hopeful, instrumental", 98, 160),

    # ---------------------------------------------------------------- 6 クイズ
    "quiz-theme": S("big band game show theme, punchy brass section, swing drums, walking upright bass, piano, exciting and glamorous, instrumental", 140, 60),
    "quiz-think": S("playful thinking music, pizzicato strings, glockenspiel, clarinet, woodblock ticking, light and curious, instrumental", 110, 150),
    "quiz-lounge": S("cocktail lounge jazz piano trio, vibraphone, upright bass, soft brushes, relaxed and classy, instrumental", 96, 160),

    # ---------------------------------------------------------------- 7 電話相談
    "whyline-theme": S("warm soul jazz radio theme, Hammond organ, clean electric guitar, electric bass, live drums, friendly morning show, instrumental", 104, 60),
    "whyline-bed": S("soft acoustic jazz guitar, upright bass, light brushes, curious and friendly, mellow, instrumental", 92, 160),

    # ---------------------------------------------------------------- 8 スタンダップ
    "walk-on": S("upbeat jazz combo, walking upright bass, piano, drums, trumpet, comedy club walk-on music, cheeky and fun, instrumental", 150, 50, take=1),
    "comedy-club": S("very quiet late night jazz trio in a comedy club, soft piano, upright bass, brushes, background, instrumental", 100, 160),

    # ---------------------------------------------------------------- 9 キリマンジャロ
    "benga": S("East African guitar band, bright interlocking clean electric guitars, bass guitar, live drums, shakers, joyful and dancing, instrumental", 124, 150),
    "mountain": S("cinematic acoustic, fingerpicked acoustic guitar, piano, rising string section, soft drums, majestic mountain, hopeful, instrumental", 84, 160),
    "porch-piano": S("old-fashioned upright piano, gentle ragtime feel, homely and tender, grandmother's living room, instrumental", 84, 160),
    "higher": S("uplifting acoustic folk rock, heartfelt male vocal, strummed acoustic guitars, stomps and hand claps, kick drum, mandolin, gang vocals, anthemic", 116, 170, """[Verse]
One more step and one more breath
The stars are close enough to touch
My legs are lead, my head is spinning
But I never wanted something this much

[Pre-Chorus]
And the guide is singing softly
Keep your eyes upon the light

[Chorus]
Pole pole, we're going higher
Slowly, slowly, through the night
Pole pole, a little higher
Till the morning turns the mountain bright

[Verse]
Grandpa had a picture on the wall
Of a mountain made of cloud and snow
Now I'm carrying his compass in my pocket
To the place he always wanted to go

[Chorus]
Pole pole, we're going higher
Slowly, slowly, through the night
Pole pole, a little higher
Till the morning turns the mountain bright

[Bridge]
Hey, hey, one more step
Hey, hey, one more breath

[Chorus]
Pole pole, we're going higher
Till the morning turns the mountain bright"""),

    # ---------------------------------------------------------------- 10 星
    "campfire": S("campfire acoustic guitar strumming, harmonica, soft shaker, warm and relaxed, folk, under the stars, instrumental", 88, 150),
    "night-sky": S("slow and wondrous, piano, celesta, harp, soft string section, starry night sky, peaceful, instrumental", 66, 160),
    "lyre": S("ancient Greek style, plucked lyre and harp, wooden flute, frame drum, mythic storytelling, mysterious, instrumental", 80, 160),

    # ---------------------------------------------------------------- 11〜13 タンザニア
    "safari": S("adventurous orchestral, strings, French horns, African hand drums, marimba, journey across Africa, uplifting, instrumental", 100, 150),
    "family-guitar": S("warm acoustic guitar and piano, light percussion, gentle, family and home, hopeful, instrumental", 90, 160),
    "taarab": S("Zanzibar taarab orchestra, oud, qanun, violin section, darbuka and frame drums, East African coastal music with Arabic influence, elegant, instrumental", 92, 150),
    "dhow": S("Arabic oud melody with acoustic guitar and frame drum, flowing and gentle, Indian Ocean coast, instrumental", 86, 160),
    "dansi": S("1960s Congolese rumba and East African dance band, bright clean electric guitars, saxophones, trumpet, congas, bass guitar, live band, instrumental", 118, 150),
    "uhuru": S("joyful East African choir, call and response, male lead vocal and choir, acoustic guitar, hand drums, shakers, celebration of freedom, uplifting gospel feel", 104, 170, """[Verse]
Light a candle on the mountain
Let it shine across the land
Where there was fear, now there is hope
We are walking hand in hand

[Chorus]
Uhuru, uhuru, uhuru na umoja
Freedom and unity
Uhuru, uhuru, uhuru na umoja
Sing it, sing it with me

[Verse]
From the coast up to the lake shore
From the mountains to the plain
Many voices, many peoples
Singing one song in the rain

[Chorus]
Uhuru, uhuru, uhuru na umoja
Freedom and unity
Uhuru, uhuru, uhuru na umoja
Sing it, sing it with me

[Bridge]
Teacher, teacher, show the way
Footprints in the ash and clay

[Chorus]
Uhuru, uhuru, uhuru na umoja
Freedom and unity"""),

    # ---------------------------------------------------------------- 14 シットコム
    "sitcom": S("bouncy 1970s TV sitcom theme played by a live band, electric bass guitar, upright piano, horn section, live drum kit, cheerful and silly, instrumental", 118, 60),
    "americana": S("warm Americana folk, acoustic guitar, fiddle, banjo, upright bass, cozy family dinner, instrumental", 96, 160),

    # ---------------------------------------------------------------- 15 スペリング
    "bee-anthem": S("sports broadcast theme recorded by a live symphony orchestra with a rock band, brass section, timpani, live drum kit, electric guitar, triumphant, instrumental", 128, 60, take=1),
    "bee-tension": S("suspenseful orchestral underscore, string quartet tremolo, pizzicato cello, soft timpani, wooden clock ticking, nervous waiting, instrumental", 90, 160),
    "fanfare": S("triumphant orchestral brass fanfare, trumpets, trombones, French horns, timpani, crash cymbals, instrumental", 110, 30),

    # ---------------------------------------------------------------- 16 料理
    "gypsy-jazz": S("gypsy jazz, two acoustic guitars with swing rhythm, violin, upright bass, cheerful Paris cafe, instrumental", 180, 160),
    "parlour": S("Victorian parlour string quartet, elegant and light, afternoon tea, graceful, instrumental", 88, 160),
    "bake-uke": S("bright ukulele strumming, glockenspiel, hand claps, whistling melody, acoustic bass, brushed snare drum, cheerful cooking show, instrumental", 116, 150),

    # ---------------------------------------------------------------- 17 怪談
    "ghost-cello": S("dark haunting solo cello, eerie prepared piano, slow and mournful, ghost story, chilling, instrumental", 60, 150),
    "celtic": S("Irish folk dance music, fiddle melody, tin whistle, bodhran frame drum, acoustic guitar, bouzouki, lively jig, instrumental", 116, 150),
    "lament": S("slow Scottish lament, solo violin playing a mournful melody, soft harp, low drone, instrumental", 64, 160),
    "music-box": S("antique music box lullaby, slightly out of tune, slow, eerie and fragile, instrumental", 72, 120),

    # ---------------------------------------------------------------- 18 ロンドン
    "london-strings": S("light orchestral, pizzicato strings, oboe, bassoon, glockenspiel, playful stroll through London, instrumental", 104, 160),
    "vlog-indie": S("acoustic indie folk pop, strummed acoustic guitar, hand claps, upright piano, tambourine, live drum kit, cheerful travel, instrumental", 112, 160),
    "mind-the-gap": S("Britpop, jangly electric guitars, bass guitar, live drums, tambourine, confident male vocal with English accent, catchy and upbeat", 124, 170, """[Verse]
Rain on the window of the Northern Line
Everybody's reading and nobody's on time
A pigeon on the platform and a busker with a song
London's going nowhere but it's going all day long

[Chorus]
Mind the gap, mind the gap
Between the train and the platform, between the map and the town
Mind the gap, mind the gap
Hold on tight, we're going underground

[Verse]
Black cabs and red buses and a bell that's got a crack
A thousand years of history and you can't go back
Tea in a paper cup and a raven on the wall
Give me one more day here and I'll never leave at all

[Chorus]
Mind the gap, mind the gap
Between the train and the platform, between the map and the town
Mind the gap, mind the gap
Hold on tight, we're going underground

[Bridge]
Look right, look left
Look right again

[Chorus]
Mind the gap, mind the gap
Hold on tight, we're going underground"""),
    "busker": S("street busker, solo acoustic guitar and warm female folk pop vocal, live and intimate, slightly raw, outdoor market", 98, 150, """[Verse]
I've got a hat on the pavement and a song in my chest
Seven pounds and a button and a ticket from the West
People walking by me with their coffee and their phones
But every now and then somebody stops and sings along

[Chorus]
So throw me a smile instead of a coin
Sing me your chorus and I'll let you join
The rain is coming down but the song keeps going round
In the middle of the busy town

[Verse]
A little girl is dancing in her yellow rubber boots
An old man taps his walking stick and hums a tune he knew
Nobody here's a stranger for the length of one guitar
For three minutes and a half, we are exactly where we are

[Chorus]
So throw me a smile instead of a coin
Sing me your chorus and I'll let you join
The rain is coming down but the song keeps going round
In the middle of the busy town"""),

    # ---------------------------------------------------------------- 19 Midnight FM
    "midnight-theme": S("late night jazz, piano trio, brushed drums, upright bass, mellow tenor saxophone, quiet city at midnight, instrumental", 76, 60),
    "midnight-bed": S("quiet late night guitar, clean jazz electric guitar, soft upright bass, very mellow and sparse, instrumental", 70, 160),
    "three-am": S("slow soul ballad, smoky female soul vocal, Rhodes electric piano, bass guitar, soft live drums, intimate late night", 68, 170, """[Verse]
The clock says three and the street is still
There's a light on in the window on the hill
I made a cup of tea that I forgot to drink
And now I'm sitting here with too much time to think

[Chorus]
Three a.m., three a.m.
Talking to the ceiling like it's an old friend
The world's asleep but I'm awake again
At three a.m.

[Verse]
Somewhere there's a baker with his hands in the dough
And a driver on a highway with a long way to go
And a nurse is walking softly down a hospital hall
So I guess I'm not alone here after all

[Chorus]
Three a.m., three a.m.
Talking to the ceiling like it's an old friend
The world's asleep but I'm awake again
At three a.m."""),
    "night-bus": S("gentle indie folk, soft breathy male vocal, fingerpicked acoustic guitar, cello, light brushed drums, melancholy and warm", 84, 170, """[Verse]
Last bus home and the windows are fogged
I write your name with my finger and it slowly dissolves
The driver's playing something from nineteen eighty-four
And a girl is fast asleep against the door

[Chorus]
Night bus, carry me home
Through the orange streets and the quiet unknown
Everyone here is a little alone
Night bus, carry me home

[Verse]
Takeaway shops with their shutters half down
A fox in the road like he owns the whole town
Every stop's a story that I'll never know
Every face a window and a long way to go

[Chorus]
Night bus, carry me home
Through the orange streets and the quiet unknown
Everyone here is a little alone
Night bus, carry me home"""),
    "lighthouse": S("emotional piano ballad, pure female vocal, grand piano, cello, sparse and spacious, tender and hopeful", 70, 170, """[Verse]
When the night is wide and the sea is high
And you can't see the line between the water and the sky
When the radio is static and the map is wrong
Look for me, I've been here all along

[Chorus]
I'll be your lighthouse
Turning in the dark
I'll be your lighthouse
A small and steady spark
However far you wander
However long you roam
I'll be your lighthouse
I'll bring you home

[Verse]
I can't calm the wind and I can't stop the rain
I can't carry you or take away the pain
But every single night I'll keep the window bright
And you will always know which way is right

[Chorus]
I'll be your lighthouse
Turning in the dark
I'll be your lighthouse
I'll bring you home"""),
    "diner": S("jazz ballad, warm male baritone crooner vocal, tenor saxophone, upright bass, brushed drums, soft piano, late night diner, 1950s", 72, 170, """[Verse]
There's a diner on the corner where the coffee never ends
Where the waitress knows my order and the jukebox knows my friends
I take the booth beside the window when the city's turning blue
And I watch the rain come down and I think of you

[Chorus]
Pour me one more cup, Louise
Play that song again, if you please
The night is long and the pie is sweet
And the lonely hearts all have a seat
In the diner on the corner of the street

[Saxophone Solo]

[Verse]
Truckers and the poets and the night shift from the mill
Everybody's running and the clock is standing still
And when the morning finds me and the neon lights go out
I'll still be here remembering what love was all about

[Chorus]
Pour me one more cup, Louise
Play that song again, if you please
In the diner on the corner of the street"""),
    "open-window": S("bossa nova, soft breathy female vocal in English, nylon string guitar, gentle brushed percussion, flute, upright bass, warm summer evening", 128, 170, """[Verse]
Leave the window open, let the evening in
Hear the city breathing, let the night begin
Little one is sleeping, hush now, not a sound
Only the guitar and the moon going round

[Chorus]
Slowly, slowly, close your eyes
Underneath the open skies
Every star is singing low
Softly, softly, let it go

[Verse]
I will sing the old songs that my mother sang
In a kitchen far away when the evening rang
Rock you in the shadow, hold you in the light
Everything is gentle in the middle of the night

[Chorus]
Slowly, slowly, close your eyes
Underneath the open skies
Every star is singing low
Softly, softly, let it go"""),
    "morning-will-come": S("uplifting gospel soul, powerful male lead vocal, gospel choir, piano, Hammond organ, bass guitar, live drums, hopeful and rising", 82, 180, """[Verse]
When the night is long and the road is cold
And you've got more worries than your heart can hold
When the clock is ticking and the phone won't ring
And you can't remember how it feels to sing

[Chorus]
Morning will come, morning will come
Over the hills like a rising drum
Hold on, hold on, the night is nearly done
Morning will come

[Verse]
Somebody's baking bread down on the corner store
Somebody's driving home who's never been this tired before
Somebody's rocking babies with a lullaby
And all of us are waiting for the same blue sky

[Chorus]
Morning will come, morning will come
Over the hills like a rising drum
Hold on, hold on, the night is nearly done
Morning will come

[Bridge]
I can see it, I can see it
Gray then pink then gold
I can feel it, I can feel it
Warming up the cold

[Chorus]
Morning will come, morning will come
Hold on, hold on, the night is nearly done
Morning will come"""),

    # ---------------------------------------------------------------- 20 コンテナ
    "talk-theme": S("inspiring piano and strings, light live drums, building and hopeful, keynote talk, instrumental", 96, 60),
    "talk-bed": S("solo acoustic grand piano and soft cello, gentle and thoughtful chamber music, instrumental", 80, 160),
    "harbour": S("maritime folk, piano accordion, acoustic guitar, fiddle, upright bass, rolling and swaying, instrumental", 104, 160, take=1),
    "shanty": S("traditional English sea shanty, group of male sailors singing together in unison and harmony, unaccompanied voices, foot stomps and hand claps, call and response, hearty", 100, 90, """[Verse]
Oh the ship is in the harbour and the tide is running high
Haul away, boys, haul away
There's a box for every sailor and a box for every sky
Haul away, boys, haul away

[Chorus]
Haul away, haul away
We'll load her up by the break of day
From the river to the ocean and the ocean to the bay
Haul away, boys, haul away

[Verse]
There's sugar and there's sneakers and there's coffee from the hills
Haul away, boys, haul away
And a thousand rubber duckies that are swimming round there still
Haul away, boys, haul away

[Chorus]
Haul away, haul away
We'll load her up by the break of day
From the river to the ocean and the ocean to the bay
Haul away, boys, haul away"""),

    # ---------------------------------------------------------------- 単語のふり返り
    "words-guitar": S("soft fingerpicked nylon guitar, calm and warm, gentle study music, instrumental", 76, 160),
    "words-harp": S("gentle harp and soft strings, calm and clear, peaceful, instrumental", 72, 160),
    "words-vibes": S("mellow vibraphone and upright bass, soft brushes, calm jazz, instrumental", 84, 160),
}


def has_vocals(name):
    return bool(SONGS[name.removesuffix("-inst")]["lyrics"]) and not name.endswith("-inst")


def path(name):
    return OUT / f"{name}.flac"


def all_files():
    """作る曲の名前（歌のある曲は歌なし版も）"""
    out = []
    for name, s in SONGS.items():
        out.append(name)
        if s["lyrics"]:
            out.append(name + "-inst")
    return out


def models(with_lm=True):
    sys.path.insert(0, str(ACE))
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler

    dit, lm = AceStepHandler(), LLMHandler()
    # 部品は GPU に置いたままにする（CPU に逃がすとメモリを7〜8GB使い、VS Code が落ちた）
    msg, ok = dit.initialize_service(project_root=str(ACE), config_path=MODEL, device="cuda",
                                     offload_to_cpu=False, offload_dit_to_cpu=False, quantization="int8_weight_only")
    if not ok:
        sys.exit(f"ACE-Step が動かない: {msg}")
    if not with_lm:  # sft は GPU を多く使うので、曲の設計図を作る LM は載せない
        return dit, lm
    lm_name = next((m for m in ("acestep-5Hz-lm-0.6B", "acestep-5Hz-lm-1.7B") if (ACE / "checkpoints" / m).exists()), None)
    msg, ok = lm.initialize(checkpoint_dir=str(ACE / "checkpoints"), lm_model_path=lm_name,
                            backend="pt", device="cuda", offload_to_cpu=False) if lm_name else ("LM がない", False)
    print("LM:", lm_name, "OK" if ok else f"なし（{msg}）")
    return dit, lm


def check(names):
    """できた曲を ACE-Step に聞かせて、どんな曲に聞こえるか（楽器・歌の有無）を書き出す"""
    from acestep.inference import understand_music
    dit, lm = models()
    for name in names or [n for n in all_files() if path(n).exists()]:
        codes = dit.convert_src_audio_to_codes(str(path(name)))
        r = understand_music(lm, codes, temperature=0.3)
        words = len((r.lyrics or "").split())
        print(f"{name} | {r.caption} | 歌詞{words}語", flush=True)


def generate(want):
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    todo = [n for n in all_files() if (n in want or n.removesuffix("-inst") in want) or (not want and not path(n).exists())]
    if not todo:
        print("作る曲はない")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    dit, lm = models(with_lm=THINK)
    tmp = OUT / "tmp"
    for i, name in enumerate(todo, 1):
        base = name.removesuffix("-inst")
        s = SONGS[base]
        inst = name.endswith("-inst") or not s["lyrics"]
        cap = s["caption"] + (", instrumental version" if name.endswith("-inst") else "") + ", " + REAL
        print(f"[{i}/{len(todo)}] {name}（{s['seconds']}秒）")
        params = GenerationParams(caption=cap[:512], lyrics="[Instrumental]" if inst else s["lyrics"],
                                  instrumental=inst, vocal_language="unknown" if inst else "en",
                                  bpm=s["bpm"], keyscale=s["key"], duration=float(s["seconds"]),
                                  inference_steps=8 if "turbo" in MODEL else 32, shift=3.0 if "turbo" in MODEL else 1.0,
                                  guidance_scale=7.0, seed=zlib.crc32(f"{name}.{s['take']}".encode() if s["take"] else name.encode()) % 100000,
                                  thinking=THINK, use_cot_caption=False, use_cot_language=False)
        cfg = GenerationConfig(batch_size=1, use_random_seed=False, audio_format="flac")
        res = generate_music(dit, lm, params, cfg, save_dir=str(tmp))
        if not res.success:
            print("  失敗:", res.error)
            continue
        shutil.copy(res.audios[0]["path"], path(name))
    shutil.rmtree(tmp, ignore_errors=True)
    print("できた")


def main():
    light.ensure()  # 優先度を下げ、メモリを5GBまでにして動かし直す（VS Code が落ちないように）
    args = sys.argv[1:]
    if args[:1] == ["--check"]:
        sys.path.insert(0, str(ACE))
        check(args[1:])
    else:
        generate(args)


if __name__ == "__main__":
    main()
