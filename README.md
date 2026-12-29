# Yamaha Grand Piano

My church's Yamaha Grand Piano. I recorded it with two Rode M5 microphones placed inside the piano above the strings with 3D-printed brackets. I recorded 3.5 hours of audio for this plugin to get as accurate of a representation as possible. This includes every other key press at multiple velocities, held out as well as short blips to obtain the damped decay of the strings. I also did my best to capture the acoustics of the piano itself, not just the strings. This includes impulse responses of the whole piano (wood, soundboard, etc.) as well as with the string dampers lifted to capture the sustained impulse response. Additionally, I recorded samples of the hammers sliding against each other, the pedal noises, and the tapping of the keys. This is about as close as it gets to playing the real thing. (Take a listen!)[https://pkcubed.net/plugins/yamaha-grand-piano/]

<img width="2496" height="1504" alt="image" src="https://github.com/user-attachments/assets/73a9ef15-022f-4652-95b7-9f110f3bb6ae" />

## Controls

- Key Taps - The level of the sound of the keys hitting the bottom when you play them. They get louder the harder you play.  
- Hammers - The level of the hammers and dampers falling back when you let go of a key.  
- Pedals - The level of the noises the sustain and soft pedals make going down and coming back up.  
- Knock - Adjusts the amount of hammer and wood knock that is added under each note.  
- Tone - Just a brightness/darkness EQ placed on the piano, but not the mechanical sounds.  
- Soften - This adds an attack time to the ADSR envelope of the sounds played.  
- Release - This is the release time of the ADSR envelope of the sounds. I leave it at 0.7s.  
- Resonance - The level of the piano itself ringing after you let go of a note, and of the other strings ringing along while the sustain pedal is down. This was made from recordings of short notes and of me knocking on the piano. 50% sounds the closest to the real thing.  
- Drift - This adds a pitch warble to the piano.  
- Tuning - This knob goes from in tune at 0 to as recorded at 100%.  
- Room - Introduces a room reverb to give the piano a space. This is separate from the resonance, which is just the piano.  
- Volume - Adjusts the overall output volume of the plugin.  
---
- Soft Pedal - Makes the notes a little quieter and mellower. I didn't record notes with this pedal down, so this one is simulated.  
- Sostenuto Pedal - Holds only the notes you already have down when you press it. Anything you play after that works like normal.  
- Sustain Pedal - Holds the notes until you release the pedal, and lets the rest of the strings ring along. Half pedaling works if your pedal supports it. In your DAW, you may want to link your MIDI pedal to this control and disable "Foot pedal controls note off".  

## Details
This plugin runs as a 64-bit VST3 on Windows, Linux, and Mac, and also as an Audio Unit on Mac (for Logic and GarageBand). It's been tested standalone and in FL Studio so far. The Mac version is new and hasn't been tried in a music program yet. I build it upon the DPF framework, which of course uses Pugl for windowing, and PlutoVG for graphics.

## Requirements
Right now, this plugin requires about 300 MB of memory and 230 MB of disk space.

## Installation Instructions
1. Download the zip for your system from the [Releases page](../../releases) and unzip it.
2. On Windows and Linux, copy the whole `YamahaGrandPiano.vst3` folder into your VST3 folder, replacing the older one if you have it:
   - **Windows:** `C:\Program Files\Common Files\VST3`
   - **Linux:** `~/.vst3` (create it if it doesn't exist)

   On **Mac**, double-click `Install Yamaha Grand Piano.pkg` instead. If macOS blocks it, go to System Settings > Privacy & Security and click "Open Anyway".
3. Rescan plugins in your music program. In FL Studio, that's Options > Manage plugins > Find installed plugins.

## Credits
FreeType Project - Fonts (Cardo and Fira Sans)

## License
- Code: MIT, see [LICENSE](LICENSE)
- Recordings and samples: CC BY 4.0, see [LICENSE-CC-BY-4.0](LICENSE-CC-BY-4.0). You can use them for anything, including commercial work, as long as you credit PKCubed.
- Built with DPF, Pugl and PlutoVG. Portions of this software are copyright (C) The FreeType Project (www.freetype.org). Fonts: Cardo and Fira Sans. Their licenses are in [packaging/third-party-licenses.txt](packaging/third-party-licenses.txt).

Music you make with this plugin is yours. No credit needed.
