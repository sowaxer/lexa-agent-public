# Lexa Agent — © Vurix Research — MIT

## Third-party notices

Lexa Agent itself is released under the MIT License (see `LICENSE`). This file lists the third-party software and data that reach your computer with the Lexa installer: where each one comes from and its license. For copyleft licenses (GPL, LGPL, AGPL) the source code is linked from the table; the project pages above are the upstream sources. Components that you install yourself, outside the Lexa installer, are not listed.

This file is generated from `packaging/terceros.json` by `packaging/licencias_terceros.py`. Do not edit it by hand. "Unconfirmed" means the license was not checked against the upstream source.

### 1. Included in the Lexa package

| Component | Version | License | Source | Note |
|---|---|---|---|---|
| Phosphor Icons (LexaBold) | not pinned | MIT | [link](https://github.com/phosphor-icons) | The icons in app/data/icons/LexaBold/ come from Phosphor Icons. The MIT notice ships with them. Attribution: Copyright (c) 2023 Phosphor Icons |
| OpenJarvis (adapted detection patterns) | not pinned | Apache-2.0 | [link](https://github.com/open-jarvis/OpenJarvis) | voice/bin/voz_seguridad.py adapts patterns from security/injection_scanner.py. Lexa's version is modified. The upstream repository has no NOTICE file. Attribution: Adapted from OpenJarvis (Apache-2.0). The license applies to the adapted code; keep this notice with the file. |

#### Full license text: Phosphor Icons (LexaBold) (MIT)

```text
MIT License

Copyright (c) 2023 Phosphor Icons

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

#### Full license text: OpenJarvis (adapted detection patterns) (Apache-2.0)

```text
                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to the Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by the Licensor and
      subsequently incorporated within the Work.

   2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

   3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding any notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

   5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

   6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

   7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

   8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

   9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

   END OF TERMS AND CONDITIONS

   Copyright 2025 The OpenJarvis Authors

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
```

### 2. Installed or built by the installer

| Component | Version | License | Source | Note |
|---|---|---|---|---|
| Piper TTS (piper-tts) | 1.8.0 | GPL-3.0-or-later | [link](https://github.com/OHF-voice/piper1-gpl) | Installed with pip into a private venv (~/.local/share/voz/piper). Its dependencies are listed below. |
| ONNX Runtime | not pinned | MIT | [link](https://github.com/microsoft/onnxruntime) | Pulled in by piper-tts and by onnx-asr. Not pinned. |
| pathvalidate | not pinned | MIT | [link](https://github.com/thombashi/pathvalidate) | Pulled in by piper-tts. Not pinned. |
| Piper voice es_AR-daniela-high | commit 375a0fe641de | CC-BY-SA-4.0 | [link](https://huggingface.co/rhasspy/piper-voices) | Voice model from rhasspy/piper-voices (repository license MIT). The model card gives the training dataset (OpenSLR 61) as CC BY-SA 4.0. The installer downloads the files at a pinned revision and checks their sha256. Lexa does not redistribute them. Attribution: CC BY-SA 4.0: credit the voice and its dataset and link the license. If you redistribute the voice model, share it under the same license. |
| Piper voice en_GB-jenny_dioco-medium | commit 375a0fe641de | LicenseRef-Jenny-Dioco | [link](https://github.com/dioco-group/jenny-tts-dataset) | Voice model from rhasspy/piper-voices, trained on the Jenny (Dioco) dataset, whose own license text applies. Commercial use is permitted. The installer downloads it at a pinned revision and checks its sha256. Attribution: Attribution is required in software that generates audio in response to a user action: refer to the voice as "Jenny" and, where practical, "Jenny (Dioco)". |
| Whisper small, ONNX conversion (onnx-community/whisper-small) | not pinned | Apache-2.0 | [link](https://github.com/openai/whisper) | Model weights from OpenAI Whisper small, converted to ONNX by onnx-community. The license shown is the original model's (Hugging Face card of openai/whisper-small). The conversion declares no license of its own. The Whisper code is MIT. Attribution: Whisper is by OpenAI. Keep the original model's license terms (Apache-2.0). |
| hyprwhspr (dictation) | not pinned | MIT | [link](https://github.com/goodroot/hyprwhspr) | Installed by running its installer script from hyprwhspr.com with bash (on Arch-based systems it comes from the AUR instead). No version is pinned: the installer gets the current release. That installer also builds python-evdev and onnx-asr into its own venv. |
| onnx-asr | not pinned | MIT | [link](https://github.com/istupakov/onnx-asr) | Installed in the hyprwhspr venv. Lexa uses it to load Whisper and Parakeet. Not pinned. |
| python-evdev | not pinned | BSD-3-Clause | [link](https://github.com/gvalkov/python-evdev) | Built for the Python of the hyprwhspr venv by the dictation installer (instalar-lexa). Not pinned. |
| gtk4-layer-shell | 1.3.0 | MIT | [link](https://github.com/wmww/gtk4-layer-shell) | From your distribution where it has a package. On Ubuntu 24.04 and derivatives, the installer builds this version with meson from its source tarball (checksum verified) and puts it in the system library path. |
| ydotool | 1.0.4 | AGPL-3.0 | [link](https://github.com/ReimuNotMoe/ydotool) | From your distribution where it has a package. On Ubuntu 24.04 and derivatives, the installer builds this version from its source tarball (checksum verified) and installs it in /usr/local/bin. Lexa does not modify it. |
| yay (AUR package yay-bin) | commit a2812a593d40 | GPL-3.0 | [link](https://github.com/Jguer/yay) | Arch-based systems only, and only when neither yay nor paru is installed. The version is the AUR commit pinned in instalar-lexa. The license is that of the yay project. |

### 3. Downloaded on first use

| Component | Version | License | Source | Note |
|---|---|---|---|---|
| Parakeet TDT 0.6B v3, ONNX conversion (istupakov/parakeet-tdt-0.6b-v3-onnx) | not pinned | CC-BY-4.0 | [link](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) | Local speech model, downloaded the first time it is used or from Settings (never part of the package). Attribution: Parakeet TDT 0.6B v3 was created by NVIDIA (CC BY 4.0). The ONNX conversion is by istupakov. Credit NVIDIA as the original author, link the license, and note that the model was converted. |

### 4. System packages installed by the installer

| Component | Version | License | Source | Note |
|---|---|---|---|---|
| uv | not pinned | Apache-2.0 OR MIT | [link](https://github.com/astral-sh/uv) | Used to create the Piper venv when it is available; otherwise python3 -m venv is used. |
| Python | not pinned | Unconfirmed (see note) | [link](https://www.python.org/) | Runtime for Lexa. Its license is not checked against the upstream source here. |
| PyGObject | not pinned | LGPL-2.1 | [link](https://github.com/GNOME/pygobject) | Source code: link above. |
| pycairo | not pinned | LGPL-2.1 OR MPL-1.1 | [link](https://github.com/pygobject/pycairo) | Source code: link above. The project ships the MPL 1.1 text, not MPL 2.0. |
| GTK 4 | not pinned | LGPL-2.1-or-later | [link](https://gitlab.gnome.org/GNOME/gtk) | Source code: link above. |
| libadwaita | not pinned | LGPL-2.1 | [link](https://github.com/GNOME/libadwaita) | Source code: link above. |
| libsecret | not pinned | LGPL-2.1-or-later | [link](https://gitlab.gnome.org/GNOME/libsecret) | Source code: link above. Used to keep API keys encrypted in the system keyring. |
| PipeWire (pipewire, pipewire-audio, pipewire-pulse, pipewire-alsa) | not pinned | MIT | [link](https://github.com/PipeWire/pipewire) | Audio server; the pipewire-alsa bridge is installed only where ALSA does not already go through PipeWire. |
| WirePlumber | not pinned | MIT | [link](https://gitlab.freedesktop.org/pipewire/wireplumber) | Session manager for PipeWire. |
| libpulse (PulseAudio client library) | not pinned | Unconfirmed (see note) | [link](https://gitlab.freedesktop.org/pulseaudio/pulseaudio) | Not checked against the upstream license text here. |
| wtype | not pinned | MIT | [link](https://github.com/atx/wtype) | Types text on Wayland. |
| wl-clipboard | not pinned | GPL-3.0 | [link](https://github.com/bugaevc/wl-clipboard) | Source code: link above. |
| jq | not pinned | MIT | [link](https://github.com/jqlang/jq) | JSON processor. |
| libnotify | not pinned | LGPL-2.1 | [link](https://github.com/GNOME/libnotify) | Source code: link above. |
| Zenity | not pinned | LGPL-2.1 | [link](https://github.com/GNOME/zenity) | Source code: link above. |
| libcanberra | not pinned | Unconfirmed (see note) | [link](https://gitlab.freedesktop.org/pulseaudio/libcanberra) | Sound event library. Not checked against the upstream license text here. |
| freedesktop sound theme | not pinned | Unconfirmed (see note) | [link](https://gitlab.freedesktop.org/xdg/sound-theme-freedesktop) | Upstream COPYING not reached from here. Sounds are used as they come in the package. If it is redistributed, check the license that applies to each file. |
| playerctl | not pinned | LGPL-3.0 | [link](https://github.com/altdesktop/playerctl) | Source code: link above. |
| grim | not pinned | MIT | [link](https://github.com/emersion/grim) | Screenshot tool for Wayland. |
| Git | not pinned | GPL-2.0-only | [link](https://github.com/git/git) | Source code: link above. |
| curl | not pinned | curl | [link](https://github.com/curl/curl) | Used to download files. |
| diffutils | not pinned | Unconfirmed (see note) | [link](https://www.gnu.org/software/diffutils/) | Not checked against the upstream license text here. |
| GCC (build tools for ydotool and gtk4-layer-shell) | not pinned | Unconfirmed (see note) | [link](https://gcc.gnu.org/) | Compiler, used on your machine only when a source build is needed. Lexa does not ship it. Not checked against the upstream license text here. |
