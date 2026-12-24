#!/usr/bin/env python3
"""Готовит исходный проект (SoundCraft) к сборке AI Звук. Запускается перед сборкой (studio/build/package.sh).

Исходный код в репозитории лежит БЕЗ наших правок — как в storytold/soundcraft (ревизия в studio/UPSTREAM),
кроме моста страницы (apps/soundcraft-web: web.rs, web/bridge.rs, index.html) и Cargo.toml. Всё остальное, чем
AI Звук отличается внутри редактора, — точечные замены ниже; они делаются в рабочей копии на машине сборки.
Если исходный проект изменил место, которое мы правим, сборка остановится здесь и назовёт его.

Перевод: studio/i18n/ru.tsv (английский <TAB> русский) → crates/ui-egui/locales/ru/mod.rs.

Повторный запуск ничего не портит: сделанная замена распознаётся и пропускается.
"""
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
NAME = 'AI Звук'
UPSTREAM_NAME = 'SoundCraft'
# Адрес-метка: по нему страница (studio/web/studio.js) узнаёт «Все приложения» и уходит на homeUrl.
HOME_MARK = 'https://studio.invalid/home'
done = []


def stop(path, what, detail):
    sys.exit(f'prepare.py: {path}: «{what}» — {detail}. Исходный проект изменил это место: поправьте studio/build/prepare.py.')


def edit(path, old, new, what, count=1):
    p = ROOT / path
    s = p.read_text(encoding='utf-8')
    grows = old in new  # замена дописывает к старому тексту: сделана, если новый текст уже есть
    if (new in s) if grows else (old not in s and (not new or new in s)):
        done.append(f'= {what}')
        return
    if s.count(old) != count:
        stop(path, what, f'ожидалось {count} вхождений, найдено {s.count(old)}')
    p.write_text(s.replace(old, new), encoding='utf-8')
    done.append(f'+ {what}')


U = 'crates/ui-egui/src/'

# 1. Русский язык: ещё один язык интерфейса, он же по умолчанию.
L = U + 'localization.rs'
edit(L, '#[path = "../locales/zh-Hans/mod.rs"]\nmod zh_hans;\n', '#[path = "../locales/zh-Hans/mod.rs"]\nmod zh_hans;\n#[path = "../locales/ru/mod.rs"]\nmod ru;\n', 'русский: модуль')
edit(L, 'Cell::new(Language::English)', 'Cell::new(Language::Russian)', 'русский: до первого кадра')
edit(L, 'pub enum Language {\n    #[default]\n    #[serde(rename = "en")]\n    English,\n', 'pub enum Language {\n    #[serde(rename = "en")]\n    English,\n    #[default]\n    #[serde(rename = "ru")]\n    Russian,\n', 'русский: язык')
edit(L, 'pub const ALL: [Self; 5] = [Self::English,', 'pub const ALL: [Self; 6] = [Self::Russian, Self::English,', 'русский: в списке')
edit(L, '            Self::English => "en",\n', '            Self::English => "en",\n            Self::Russian => "ru",\n', 'русский: метка')
edit(L, '            Self::English => "English",\n', '            Self::English => "English",\n            Self::Russian => "Russian",\n', 'русский: имя')
edit(L, '            Self::PortugueseBrazil | Self::French | Self::Spanish => number.replace', '            Self::PortugueseBrazil | Self::French | Self::Spanish | Self::Russian => number.replace', 'русский: запятая в числах')
edit(L, '            Self::English => source,\n', '            Self::English => source,\n            Self::Russian => ru::translate(source).unwrap_or(source),\n', 'русский: перевод')
edit(L, '        Language::English => &[],\n', '        Language::English => &[],\n        Language::Russian => ru::ERROR_TEMPLATES,\n', 'русский: сообщения')

rows, seen = [], set()
for line in (ROOT / 'studio/i18n/ru.tsv').read_text(encoding='utf-8').split('\n'):
    if line.startswith('#') or '\t' not in line:
        continue
    en, ru = line.split('\t', 1)
    if not ru.strip() or en in seen:
        continue
    seen.add(en)
    rows.append((en, ru.replace(UPSTREAM_NAME, NAME)))
es = (ROOT / 'crates/ui-egui/locales/es/mod.rs').read_text(encoding='utf-8')
block = es[es.find('\nerror_templates! {'):]
errors = set(re.findall(r'^\s+"((?:[^"\\]|\\.)*)" =>', block, re.M))
if len(errors) < 100:
    stop('crates/ui-egui/locales/es/mod.rs', 'сообщения об ошибках', 'список шаблонов не найден')
mod = ['//! Русский перевод AI Звук. Собран из studio/i18n/ru.tsv (studio/build/prepare.py); правьте таблицу.', '',
       '#[rustfmt::skip]', 'pub(super) fn translate(source: &str) -> Option<&\'static str> {', '    Some(match source {']
mod += [f'        "{en}" => "{ru}",' for en, ru in rows]
mod += ['        _ => return None,', '    })', '}', '', '#[rustfmt::skip]', 'pub(super) const ERROR_TEMPLATES: &[(&str, &str)] = &[']
mod += [f'    ("{en}", "{ru}"),' for en, ru in rows if en in errors]
mod += ['];', '']
(ROOT / 'crates/ui-egui/locales/ru').mkdir(parents=True, exist_ok=True)
(ROOT / 'crates/ui-egui/locales/ru/mod.rs').write_text('\n'.join(mod), encoding='utf-8')
done.append(f'+ перевод: строк {len(rows)}, сообщений {sum(1 for en, _ in rows if en in errors)}')

# 2. Наружу программа не ссылается.
edit(U + 'panels/about.rs', '                    ui.hyperlink_to("getartcraft.com/apps/soundcraft", "https://getartcraft.com/apps/soundcraft");\n                    ui.hyperlink_to(crate::localization::text("Join us on Discord"), "https://discord.gg/artcraft");\n',
     f'                    ui.hyperlink_to("Все приложения", "{HOME_MARK}");\n', 'ссылки в «О программе»')

# 3. В строке меню справа — «Все приложения» и «ИИ» (меню помощника); «Выход» и проверка обновлений в браузере не нужны.
edit(U + 'services.rs', '    pub list_templates: Option<ListTemplatesFn>,\n', '    pub list_templates: Option<ListTemplatesFn>,\n    /// AI Звук: меню «ИИ» страницы в этой точке холста.\n    pub ai_assist: Option<Box<dyn Fn(f32, f32)>>,\n', 'крючок страницы')
edit(U + 'menus.rs', '                    ui.label(egui::RichText::new(title).color(t.text_dim));\n', '''                    if app.services.ai_assist.is_some() {
                        let home = ui.button("Все приложения").on_hover_text("Вернуться на главную страницу со всеми приложениями");
                        if home.clicked() {
                            ui.ctx().open_url(egui::OpenUrl::new_tab("%s"));
                        }
                        let ai = ui.button(egui::RichText::new("✨ ИИ").strong()).on_hover_text("ИИ для названий дорожек и клипов, маркеров и комментариев");
                        if ai.clicked()
                            && let Some(open) = app.services.ai_assist.as_ref()
                        {
                            open(ai.rect.min.x, ai.rect.max.y + 6.0);
                        }
                        ui.add_space(6.0);
                    }
                    ui.label(egui::RichText::new(title).color(t.text_dim));
''' % HOME_MARK, 'кнопки «Все приложения» и «ИИ»')
edit(U + 'menus.rs', 'if app.update_services_allowed() && ui.button(', 'if app.services.ai_assist.is_none() && app.update_services_allowed() && ui.button(', 'без проверки обновлений')
edit(U + 'menus.rs', '                        if ui.button(crate::localization::text("Quit")).clicked() {', '                        if app.services.ai_assist.is_none() && ui.button(crate::localization::text("Quit")).clicked() {', 'без «Выхода»')

# 4. Значок и название программы (id, папки настроек и ключи не трогаем).
edit(U + 'framework.rs', '../../../assets/app-icon/hicolor/128x128/apps/ai.storyteller.soundcraft.png', '../../../studio/web/apple-touch-icon.png', 'значок программы')
edit(U + 'framework.rs', 'AppInfo { id: "soundcraft", name: "SoundCraft"', f'AppInfo {{ id: "soundcraft", name: "{NAME}"', 'название: framework.rs')
_w = (ROOT / U / 'os_window.rs').read_text(encoding='utf-8')
if f'"{NAME}"' not in _w:
    if _w.count('=> "SoundCraft",') < 1:
        stop(U + 'os_window.rs', 'название', 'строка не найдена')
    (ROOT / U / 'os_window.rs').write_text(_w.replace('=> "SoundCraft",', f'=> "{NAME}",', 1), encoding='utf-8')
done.append('+ название: os_window.rs')
edit(U + 'dialogs.rs', '                Dialog::NewSession { name: "Untitled".into(), sample_rate', '                Dialog::NewSession { name: "Без названия".into(), sample_rate', 'имя нового проекта')
edit('crates/engine/src/cmd/file.rs', 'str_param(p, "name").unwrap_or("Untitled")', 'str_param(p, "name").unwrap_or("Без названия")', 'имя нового проекта: команда')

# 5. Сведение в MP3 (кодировщик — из общей библиотеки craft-audio).
IO = 'crates/engine/src/io.rs'
edit(IO, '    enc: Option<craft_audio::FileEncoder<Out>>,\n    reads:', '    enc: Option<Sink>,\n    reads:', 'MP3: поле')
edit(IO, '            enc: Some(enc),\n            integer:', '            enc: Some(Sink::File(Box::new(enc))),\n            integer:', 'MP3: обычный файл')
edit(IO, 'impl Bounce {\n    /// Starts a bounce of', '''/// What a bounce writes its blocks through: a PCM/FLAC file encoder, or the MP3 encoder (AI Звук).
enum Sink {
    File(Box<craft_audio::FileEncoder<Out>>),
    Mp3(Box<craft_audio::mp3::Encoder>, Out),
}

impl Sink {
    fn write(&mut self, block: &[Vec<f32>], n: usize) -> std::result::Result<(), String> {
        match self {
            Sink::File(enc) => enc.write(block, n).map_err(|e| e.to_string()),
            Sink::Mp3(enc, out) => {
                let planar: Vec<&[f32]> = block.iter().map(|c| c.get(..n).unwrap_or(c.as_slice())).collect();
                std::io::Write::write_all(out, &enc.encode(&planar)).map_err(|e| e.to_string())
            }
        }
    }

    fn finish(self) -> std::result::Result<Out, String> {
        match self {
            Sink::File(enc) => (*enc).finish().map_err(|e| e.to_string()),
            Sink::Mp3(mut enc, mut out) => {
                std::io::Write::write_all(&mut out, &enc.flush()).map_err(|e| e.to_string())?;
                Ok(out)
            }
        }
    }
}

impl Bounce {
    /// AI Звук: an MP3 bounce (constant `kbps`, mono or stereo: wider mixes are folded down). MP3 takes 32, 44.1 or
    /// 48 kHz (or 16, 22.05, 24 kHz); other session rates are refused.
    pub fn new_mp3(s: Arc<Session>, path: &Path, r: Range, kbps: u32, bus: Option<BusId>, normalize: bool) -> Result<Bounce> {
        let bad = |message: String| EngineError::BadParams("file.bounce_mix".into(), message);
        let rate = s.sample_rate.hz();
        let kbps = craft_audio::mp3::nearest_bitrate(rate, kbps)
            .ok_or_else(|| bad(format!("MP3 needs a session rate of 32, 44.1 or 48 kHz; this session runs at {rate} Hz: bounce WAV or FLAC instead")))?;
        let (_, wide, _) = bounce_layout(&s, bus, false);
        let (_, channels, _) = bounce_layout(&s, bus, wide > 2);
        let enc = craft_audio::mp3::Encoder::new(craft_audio::mp3::Config::cbr(rate, channels.clamp(1, 2), kbps)).map_err(|e| bad(e.to_string()))?;
        let opts = EncodeOptions::new(craft_audio::EncodeFormat::Wav).with_bit_depth(craft_audio::BitDepth::Float32);
        let mut job = Self::new(s, path, r, &opts, bus, normalize, wide > 2)?;
        // The WAV writer made above only checked the path and the range: its file starts over as an MP3.
        drop(job.enc.take());
        let _ = std::fs::remove_file(&job.part);
        let out = Out::create(&job.part).map_err(|err| EngineError::Io(format!("{}: {err}", path.display())))?;
        job.enc = Some(Sink::Mp3(Box::new(enc), out));
        job.integer = true;
        Ok(job)
    }

    /// Starts a bounce of''', 'MP3: кодировщик')
edit('crates/engine/src/cmd/file.rs', '    let format = craft_audio::encode_format_for(format_name).ok_or_else(|| {\n        let supported', '''    // AI Звук: MP3 mixdowns (constant bit rate, `bitrate` kbit/s, default 192).
    if format_name.eq_ignore_ascii_case("mp3") {
        let kbps = p.get("bitrate").and_then(Value::as_u64).map_or(192, |b| u32::try_from(b.clamp(8, 320)).unwrap_or(192));
        let path = if ext == "mp3" { path } else { std::path::Path::new(&path).with_extension("mp3").to_string_lossy().into_owned() };
        return crate::io::Bounce::new_mp3(e.session_arc(), std::path::Path::new(&path), r, kbps, bounce_bus(e, p)?, bool_or(p, "normalize", false));
    }
    let format = craft_audio::encode_format_for(format_name).ok_or_else(|| {
        let supported''', 'MP3: команда')
D = U + 'dialogs.rs'
edit(D, '''.selected_text(format.container().name()).show_ui(ui, |ui| {
                            for &f in EncodeFormat::ALL {
                                ui.selectable_value(format, f, f.container().name());
                            }
                        });
                        egui::ComboBox::from_label(crate::localization::text("Bit Depth")).selected_text(format!("{bit_depth}-bit")).show_ui(ui, |ui| {
                            for b in ["16", "24", "32f"] {
                                ui.selectable_value(bit_depth, b.to_string(), crate::localized_format!("{b}-bit", b = b));
                            }
                        });
''', '''.selected_text(if bit_depth.as_str() == "mp3" { "MP3" } else { format.container().name() }).show_ui(ui, |ui| {
                            for &f in EncodeFormat::ALL {
                                if ui.selectable_label(bit_depth.as_str() != "mp3" && *format == f, f.container().name()).clicked() {
                                    *format = f;
                                    if bit_depth.as_str() == "mp3" {
                                        *bit_depth = "24".into();
                                    }
                                }
                            }
                            if ui.selectable_label(bit_depth.as_str() == "mp3", "MP3").clicked() {
                                *bit_depth = "mp3".into();
                            }
                        });
                        if bit_depth.as_str() != "mp3" {
                            egui::ComboBox::from_label(crate::localization::text("Bit Depth")).selected_text(crate::localized_format!("{b}-bit", b = bit_depth)).show_ui(ui, |ui| {
                                for b in ["16", "24", "32f"] {
                                    ui.selectable_value(bit_depth, b.to_string(), crate::localized_format!("{b}-bit", b = b));
                                }
                            });
                        }
''', 'MP3: окно «Сведение»')
edit(D, 'checkbox_enabled(ui, bit_depth.as_str() != "32f", dither,', 'checkbox_enabled(ui, !matches!(bit_depth.as_str(), "32f" | "mp3"), dither,', 'MP3: без дизеринга')
edit(D, '                        let p = bounce_path(path, *format);\n                        bounce_params = Some(\n', '''                        let mp3 = std::path::Path::new(path.as_str()).with_extension("mp3");
                        let p = bounce_path(path, *format);
                        bounce_params = Some(if bit_depth.as_str() == "mp3" {
                            json!({"path": mp3.to_string_lossy(), "format": "mp3", "bitrate": 192, "normalize": normalize})
                        } else {
''', 'MP3: запуск')
edit(D, '"dither": *dither && bit_depth.as_str() != "32f"}),\n                        );\n', '"dither": *dither && bit_depth.as_str() != "32f"})\n                        });\n', 'MP3: запуск, конец')

# Окно с именем файла: поле сразу под клавиатурой, имя без расширения выделено.
edit(U + 'dialogs.rs', '    crate::widgets::named_text_field(ui.add(egui::TextEdit::singleline(path).desired_width(420.0)), label);\n    let mut params = json!({});\n',
     """    let field = crate::widgets::named_text_field(ui.add(egui::TextEdit::singleline(path).desired_width(420.0)), label);
    let (seen, now) = (field.id.with("opened"), ui.ctx().cumulative_pass_nr());
    let before = ui.data_mut(|d| d.get_temp::<u64>(seen));
    ui.data_mut(|d| d.insert_temp(seen, now));
    if before.is_none_or(|b| b + 3 < now) {
        field.request_focus();
        if let Some(mut state) = egui::TextEdit::load_state(ui.ctx(), field.id) {
            let stem = path.rfind('.').map_or(path.as_str(), |dot| path.get(..dot).unwrap_or(path.as_str())).chars().count();
            state.cursor.set_char_range(Some(egui::text::CCursorRange::two(egui::text::CCursor::new(0), egui::text::CCursor::new(stem))));
            state.store(ui.ctx(), field.id);
        }
    }
    let mut params = json!({});
""", 'имя файла сразу под клавиатурой')

# Слова общих элементов каркаса — по-русски (studio/bridge/framework_ru.rs и .tsv, одни на все наши программы).
for _e in ('rs', 'tsv'):
    shutil.copyfile(ROOT / f'studio/bridge/framework_ru.{_e}', ROOT / U / f'framework_ru.{_e}')
_c = (ROOT / 'crates/ui-egui/Cargo.toml').read_text(encoding='utf-8')
if 'craft-i18n' not in _c:
    _rev = re.search(r'^name = "craft-host"\n(?:.*\n)*?source = "git\+https://github\.com/storytold/craft-libs\?rev=([0-9a-f]{40})', (ROOT / 'Cargo.lock').read_text(encoding='utf-8'), re.M)
    if not _rev:
        stop('Cargo.lock', 'слова каркаса', 'не найдена ревизия craft-host')
    edit('crates/ui-egui/Cargo.toml', '\n[dependencies]\n', f'\n[dependencies]\ncraft-i18n = {{ git = "https://github.com/storytold/craft-libs", rev = "{_rev[1]}" }}\n', 'слова каркаса: зависимость')
edit(U + 'lib.rs', 'pub mod framework;\n', 'pub mod framework;\nmod framework_ru;\n', 'слова каркаса: модуль')
_p = ROOT / (U + 'framework.rs')
_s = _p.read_text(encoding='utf-8')
if 'framework_ru::words' in _s:
    done.append('= слова каркаса')
else:
    _s, _n = re.subn(r'Host::builder\((AppInfo \{[^{}]*\})\)', r'crate::framework_ru::words(Host::builder(\1))', _s)
    if _n != 1:
        stop(U + 'framework.rs', 'слова каркаса', f'мест: {_n}')
    _p.write_text(_s, encoding='utf-8')
    done.append('+ слова каркаса')

# === Фирменная тема внутри редактора ===

# Фирменная тема внутри редактора (studio/bridge/dwr_theme.rs, один на все наши программы): тёмная тема получает
# графитовые поверхности и приглушённый фиолетовый акцент, пока на странице выбрана «Фирменная».
U = 'crates/ui-egui/src/'
shutil.copyfile(ROOT / 'studio/bridge/dwr_theme.rs', ROOT / U / 'dwr_theme.rs')
edit(U + 'lib.rs', 'pub mod theme;\n', 'pub mod theme;\npub mod dwr_theme;\n', 'фирменная тема: модуль')
PAGE_BRAND = 'eframe::web_sys::window().and_then(|w| w.document()).and_then(|d| d.document_element()).is_some_and(|e| e.class_name().split_whitespace().any(|c| c == "studio-brand"))'


def brand_tokens(path, keep=(), **kinds):
    """Метод Tokens::brand(): каждое поле-цвет перекрашивается само (auto), кроме перечисленных."""
    s = (ROOT / path).read_text(encoding='utf-8')
    body = s.split('pub struct Tokens {', 1)[1].split('\n}', 1)[0]
    fields = [l.split(':')[0].replace('pub', '').strip() for l in body.splitlines() if l.strip().startswith('pub ') and l.strip().endswith(': Color32,')]
    how = {f: k for k, fs in kinds.items() for f in fs}
    lost = [f for f in list(how) + list(keep) if f not in fields]
    if lost or len(fields) < 15:
        stop(path, 'фирменная тема: цвета', f'нет полей: {lost}, всего {len(fields)}')
    fixed = {'solid': 'crate::dwr_theme::VIOLET', 'hover': 'crate::dwr_theme::VIOLET_HOVER', 'white': 'Color32::WHITE', 'ink': 'Color32::from_rgb(0x16, 0x12, 0x28)'}
    rows = ''.join(f'            {f}: ' + (fixed.get(how.get(f)) or f'crate::dwr_theme::{how.get(f, "auto")}(self.{f})') + ',\n' for f in fields if f not in keep)
    (ROOT / path).write_text(s + f"""
impl Tokens {{
    /// Эти же цвета в фирменной теме (crate::dwr_theme).
    pub(crate) fn brand(self) -> Self {{
        Tokens {{
{rows}            ..self
        }}
    }}
}}
""", encoding='utf-8')
    done.append(f'+ фирменная тема: {len(fields)} цветов')


brand_tokens(U + 'theme.rs', keep=('counter_bg', 'counter_text', 'mode_on', 'mode_on_text', 'mode_off_text', 'mode_grid', 'mode_grid_relative', 'slot_pre_fader', 'big_counter_bg', 'meter_bg', 'playhead', 'auto_latch'), solid=('accent',), white=('on_selection',), soft=('row_selected', 'header_selected', 'strip_selected'))
edit(U + 'theme.rs', '        RESOLVED[usize::from(is_light())]\n', """        // Фирменная тема (crate::dwr_theme).
        if !is_light() && crate::dwr_theme::on() {
            return BRAND.1;
        }
        RESOLVED[usize::from(is_light())]
""", 'фирменная тема: палитра')
edit(U + 'theme.rs', 'pub(crate) fn shared_theme() -> Arc<ThemeDef> {\n', """pub(crate) fn shared_theme() -> Arc<ThemeDef> {
    if crate::dwr_theme::on() {
        return Arc::clone(&BRAND.0);
    }
""", 'фирменная тема: каркас')
edit(U + 'theme.rs', 'pub(crate) fn builtin_theme() -> ThemeDef {\n', """pub(crate) fn builtin_theme() -> ThemeDef {
    theme_of(Tokens::DARK)
}

/// Фирменная тема (crate::dwr_theme): определение для каркаса и цвета программы, посчитанные один раз.
static BRAND: LazyLock<(Arc<ThemeDef>, Tokens)> = LazyLock::new(|| {
    let dark = Tokens::DARK.brand();
    let mut def = theme_of(dark);
    def.pins.dark.colors.insert(ColorToken::AccentText, Rgba([0xc0, 0xb4, 0xf2, 0xff]));
    let tokens = resolve_dark(&def, dark);
    (Arc::new(def), tokens)
});

/// Тема с тёмной половиной из `d`.
fn theme_of(d: Tokens) -> ThemeDef {
""", 'фирменная тема: определение')
edit(U + 'theme.rs', '    let (d, l) = (Tokens::DARK, Tokens::LIGHT);\n', '    let l = Tokens::LIGHT;\n', 'фирменная тема: светлая половина прежняя')
edit(U + 'theme.rs', '    let mut t = if mode == Mode::Light { Tokens::LIGHT } else { Tokens::DARK };\n', '    let mut t = if mode == Mode::Light { Tokens::LIGHT } else { base };\n', 'фирменная тема: основа палитры')
edit(U + 'theme.rs', 'fn resolve_tokens(theme: &ThemeDef, mode: Mode) -> Tokens {\n', """fn resolve_tokens(theme: &ThemeDef, mode: Mode) -> Tokens {
    resolve_over(theme, mode, Tokens::DARK)
}

fn resolve_dark(theme: &ThemeDef, base: Tokens) -> Tokens {
    resolve_over(theme, Mode::Dark, base)
}

/// `base` — тёмная таблица цветов, которых нет в теме каркаса.
fn resolve_over(theme: &ThemeDef, mode: Mode, base: Tokens) -> Tokens {
""", 'фирменная тема: расчёт палитры')
edit('apps/soundcraft-web/src/web.rs', '        self.app.raw_input_hook(ctx, raw);\n', '        if soundcraft_ui_egui::dwr_theme::set(' + PAGE_BRAND + ') {\n            soundcraft_ui_egui::theme::apply(ctx, soundcraft_ui_egui::theme::is_light());\n            ctx.request_repaint();\n        }\n        self.app.raw_input_hook(ctx, raw);\n', 'фирменная тема: со страницы')
edit(U + 'theme.rs', '    v.menu_corner_radius = egui::CornerRadius::same(4);\n', '    v.menu_corner_radius = egui::CornerRadius::same(4);\n    crate::dwr_theme::visuals(&mut v);\n', 'фирменная тема: заголовки окон')

print('prepare.py:', NAME)
for d in done:
    print('  ', d)
