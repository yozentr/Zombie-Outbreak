# Сборка APK для Android

Игра — обычный pygame-проект, поэтому её можно упаковать в APK через
[python-for-android](https://python-for-android.readthedocs.io/) и
[buildozer](https://buildozer.readthedocs.io/). В репозитории уже лежит готовый
`buildozer.spec`, иконка, заставка и workflow GitHub Actions.

## Что уже адаптировано под телефон

- полноэкранный запуск и letterbox-масштабирование 16:9 (без растягивания на
  экранах 19.5:9 / 20:9);
- мобильное управление включено по умолчанию: синий и красный джойстики,
  «ПЕРЕЗАРЯДКА», «РЫВОК», «БОМБА», кнопка паузы;
- касания обрабатываются как отдельные `FINGER`-события, поэтому можно
  одновременно идти и стрелять двумя пальцами;
- кнопка «Назад» на телефоне работает как `Esc`: в игре ставит паузу, в паузе
  продолжает игру, в главном меню закрывает приложение;
- рекорд сохраняется в приватную папку приложения (в APK каталог программы
  доступен только для чтения);
- шрифт DejaVu Sans Mono встроен в проект, чтобы кириллица и моноширинный вид
  не зависели от шрифтов устройства;
- звук синтезируется на месте, отдельных медиафайлов нет.

## Вариант 1. Сборка в GitHub Actions (без установки Android SDK)

Первый вариант — самый простой: APK собирает облако GitHub.

1. Запушьте проект в GitHub (репозиторий уже настроен на
   `https://github.com/yozentr/Zombie-Outbreak`).
2. Откройте вкладку **Actions** → workflow **Build Android APK**.
   Сборка запускается сама при push в `main`, либо нажмите **Run workflow**.
3. Первая сборка занимает примерно **20–40 минут** (скачиваются Android
   SDK/NDK), последующие — несколько минут благодаря кэшу.
4. Готовый файл:

   - **Actions → последний запуск → Artifacts → `zombie-outbreak-apk`**
     (нужно быть залогиненным на GitHub; внутри zip лежит APK);
   - либо, если запушить тег `v1.0.0`, workflow создаст **Release** и приложит
     APK туда — оттуда файл скачивается без входа в GitHub.

```bash
git tag v1.0.0
git push origin main --tags
```

5. Скачайте APK, перекиньте на телефон (кабель, облако, Telegram) и откройте.
   Android попросит разрешить установку из неизвестного источника — разрешите
   для файлового менеджера/браузера, которым открываете APK.

APK подписан отладочным ключом: для личного использования и тестов этого
достаточно. Для Google Play нужен release-keystore и сборка
`buildozer android release` (см. ниже).

## Вариант 2. Локальная сборка (Linux / WSL2)

Buildozer не работает на Windows напрямую. Если не хотите использовать GitHub
Actions, поставьте WSL2 с Ubuntu:

```powershell
wsl --install -d Ubuntu
```

В Ubuntu:

```bash
sudo apt update
sudo apt install -y git zip unzip openjdk-17-jdk python3-pip \
    autoconf libtool pkg-config zlib1g-dev libncurses5-dev \
    libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev

python3 -m pip install --user --upgrade buildozer cython
export PATH="$HOME/.local/bin:$PATH"
```

Затем из папки проекта (в WSL путь к диску C: начинается с `/mnt/c/...`):

```bash
cd "/mnt/c/Users/777/OneDrive/Рабочий стол/Code/Через ИИ/PlatformerZombiesAI"
buildozer -v android debug
```

Готовый APK появится в `bin/`. Первая сборка скачивает Android SDK/NDK
(несколько гигабайт) и занимает 20–40 минут.

### Release-сборка

```bash
# один раз: создайте keystore
keytool -genkey -v -keystore release.keystore -alias zombie \
        -keyalg RSA -keysize 2048 -validity 10000

# укажите путь/пароли в buildozer.spec:
# android.release_artifact = aab
# android.keystore = release.keystore
# android.keyalias = zombie
# android.keystore_password = ...
# android.keyalias_password = ...

buildozer -v android release
```

## Установка и управление на телефоне

- Телефон должен быть в **альбомной ориентации** (игра сама её включает).
- В главном меню кнопка **«МОБИЛЬНОЕ УПРАВЛЕНИЕ»** уже включена; при желании
  её можно выключить, но тогда понадобится клавиатура.
- **Синий джойстик** слева — ходьба, **красный** справа — прицел и огонь.
- **«ПЕРЕЗАРЯДКА»**, **«РЫВОК»**, **«БОМБА»** — справа от красного джойстика.
- **⏸** вверху по центру — пауза; в меню паузы кнопки
  «ПРОДОЛЖИТЬ», «В ГЛАВНОЕ МЕНЮ», «ЗВУК».
- Системная кнопка «Назад» дублирует `Esc`.

## Если игра вылетает при запуске

Начиная с версии 1.0.1 Android-сборка сама подсказывает, где она упала.
Версия 1.0.2 исправляет найденную причину вылета на Android: в сборке pygame
для `surface.so` не были скомпилированы SIMD-файлы блиттеров
(`simd_blitters_sse2.c`, `simd_blitters_avx2.c`), и Android-линкер не загружал
модуль (`dlopen failed: failed to link surface.so`). Исправление — в
`p4a-recipes/pygame/__init__.py`.

- **Красный экран «ZOMBIE OUTBREAK - startup error»** — в приложении произошла
  ошибка Python. На экране виден traceback и путь к логу `zombie_diagnostics.log`.
  Сфотографируйте экран и пришлите текст.
- **Надпись внизу слева в главном меню «прошлый запуск: <этап>»** — процесс
  оборвался на уровне нативной библиотеки (например, при инициализации
  дисплея или звука). Показывает последний пройденный этап: `pygame.init`,
  `display`, `fonts`, `sprites`, `sounds`, `save`, `overlays`, `world`,
  `game loop`.
- Каждый этап на диагностической сборке кратко подсвечивается на экране при
  старте (0,35 с) — в `main.py` и `zombie_outbreak/game.py` это вызовы
  `diagnostics.stage(...)`.

Подробный лог без экрана, если есть USB-отладка:

```
adb logcat -s python:V
adb exec-out run-as org.zombieoutbreak.zombieoutbreak cat files/zombie_diagnostics.log
```

Когда причина вылета найдена, диагностический режим можно отключить:
`DIAGNOSTIC_MODE = False` в `zombie_outbreak/diagnostics.py`.

## Частые вопросы

**APK не устанавливается.** Проверьте, что скачался файл из `bin/*.apk`
(не zip из Artifacts — его нужно распаковать). Для старых 32-битных телефонов
в `buildozer.spec` уже включена архитектура `armeabi-v7a`, для современных —
`arm64-v8a`.

**Чёрные полосы по бокам.** Это ожидаемое letterbox-масштабирование: игра
сохраняет пропорции 16:9 вместо растягивания. Полосы можно убрать, только
обрезая или растягивая картинку.

**Нет звука.** Проверьте кнопку «ЗВУК» в главном меню / паузе; на некоторых
прошивках микшер инициализируется с задержкой — звук появится после первого
касания.

**Где лежит save.json.** В приватной папке приложения
(`ANDROID_PRIVATE`), а не рядом с исходниками. При переустановке с удалением
данных рекорд сбрасывается.

**Хочу изменить название/иконку.** Название — `title` в `buildozer.spec`,
иконка и заставка — `build_assets/icon.png` и `build_assets/presplash.png`
(перегенерировать: `python tools/make_android_assets.py`).

## Файлы сборки

| Файл | Назначение |
| --- | --- |
| `buildozer.spec` | конфигурация APK: package, версия, архитектуры, SDK/NDK |
| `.github/workflows/android.yml` | облачная сборка APK и публикация артефакта/release |
| `build_assets/icon.png` | иконка приложения 512×512 |
| `build_assets/presplash.png` | заставка 1280×720 |
| `zombie_outbreak/device.py` | определение Android, путь для сохранений |
| `zombie_outbreak/diagnostics.py` | лог этапов запуска, экран ошибки, отчёт о прошлом вылете |
| `zombie_outbreak/fonts/DejaVuSansMono.ttf` | встроенный шрифт с кириллицей |
| `tools/make_android_assets.py` | генерация иконки и заставки |
