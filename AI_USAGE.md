# PR01

- Использован ИИ: да
- Модель и версия: DeepSeek 2.6.1 (build 280)
- Среда или интерфейс агента: веб-чат DeepSeek
- Затронутые компоненты: установка ROS 2 Jazzy на WSL2 (Ubuntu 24.04), настройка окружения, диагностика `turtle_teleop_key`, установка Gazebo, помощь в заполнении `environment.json` и `report.json`
- Характер помощи: пошаговые инструкции по установке, объяснение ошибок, объяснение базовых элементов ROS 2, помощь в заполнении JSON-отчётов
- Как результат был проверен независимо: команды выполнены вручную в WSL; работоспособность проверена через `ros2 node list`, `ros2 topic list`, `ros2 topic echo /turtle1/pose`, `ros2 topic hz /turtle1/pose`; все результаты совпали с ожидаемыми

# PR02

- Использован ИИ: да (`ai_used: true` в отчёте этой ПР).
- Модель и версия: DeepSeek (приложение 2.6.1, build 280)
- Среда или интерфейс агента: десктопное приложение DeepSeek для Windows
- Затронутые компоненты: создание и сборка пакета `turtle_bringup`, написание `sim.launch.py`, правка `setup.py`, запуск через `ros2 launch`, диагностика топиков `/cmd_vel` и `/turtle1/cmd_vel`, заполнение `commands.md` и `types.md`
- Характер помощи: объяснение структуры launch-файла, помощь с `data_files` в `setup.py`, разбор вывода `ros2 topic info --verbose`, объяснение разницы `>` и `|`, `source` и запуска программы, оформление `commands.md` и `types.md`
- Как результат был проверен независимо: пакет собран через `colcon build`, launch-файл запущен через `ros2 launch turtle_bringup sim.launch.py`, граф проверен через `ros2 node list --no-daemon --spin-time 2`, поведение топиков проверено через `ros2 topic info /cmd_vel --verbose` и `ros2 topic info /turtle1/cmd_vel --verbose`, движение черепашки проверено через `ros2 topic pub` и `ros2 topic echo /turtle1/pose --once`

# PR03

- Использован ИИ: да
- Модель и версия: Qwen3.8-Flash-Next
- Среда или интерфейс агента: веб-чат (диалоговый режим), код переносился в репозиторий вручную
- Затронутые компоненты: пакет `patrol` (`package.xml`, `setup.py`, `patrol/patrol.py`), тесты
  `test/conftest.py` и `test/test_patrol.py`, диагностика разрыва имён топиков
  (`/cmd_vel` против `/turtle1/cmd_vel`), оформление `evidence/pr03/demo.md`, `report.json`,
  перенос решения в основной репозиторий и схема веток (`laba3` от наполненной `main`)
- Характер помощи: объяснение ролей `rclpy.init`, конструктора ноды, `spin`, колбэков подписки и
  таймера; каркас ноды с подпиской, таймером 0.1 с и издателем `Twist`; вынесение выбора команды в
  чистую функцию `choose_command` и тесты к ней; разбор того, почему относительное имя топика
  наследует пространство имён ноды и почему правильного типа сообщения недостаточно; диагностика
  ошибок окружения (pytest 9.x несовместим с плагином `launch_testing` из Jazzy, зафиксирован
  7.4.4; venv не видит линтеры из apt; `test_flake8` при запуске из корня сканирует `build/`);
  предупреждения о стилях (`W292`, `W293`, `W391`, `I100`, `I201`) и порядок двух коммитов для отчёта
- Как результат был проверен независимо: сборка `colcon build --symlink-install` (2 packages
  finished); `python3 -m pytest test -v` из каталога пакета -> `5 passed, 1 skipped` (пропуск —
  шаблонная метка `test_copyright`, фактическая проверка `ament_copyright src/patrol` ->
  `No problems found, checked 7 files`); проверка стиля тестом `test_flake8` -> `PASSED`;
  демонстрация выполнена вручную в трёх терминалах: `ros2 node list` показал `/patrol` и
  `/turtlesim`, `ros2 node info /patrol` до remap — издатель в `/cmd_vel`, после — в
  `/turtle1/cmd_vel`; `ros2 topic info /cmd_vel --verbose` — `Subscription count: 0` при частоте
  публикаций ~10 Гц и неподвижной черепахе; после `-r cmd_vel:=/turtle1/cmd_vel` —
  `Publisher count: 1` (patrol) и `Subscription count: 1` (turtlesim),
  `timeout 10 ros2 topic hz /turtle1/cmd_vel` — 9.999-10.001 Гц за 10 с,
  `ros2 topic echo /turtle1/pose --once` — `linear_velocity 0.5`, `angular_velocity 0.3`, рост
  `x`, `y`, `theta` и движение по окружности радиусом 0.5/0.3 ~= 1.67; после `Ctrl+C` скорости
  обнулились при сохранённых координатах. Все выводы в `evidence/pr03` получены на моей машине,
  ассистентом не генерировались

# PR04

- Использован ИИ: да
- Модель и версия: Qwen3.8-Flash-Next
- Среда или интерфейс агента: веб-чат (диалоговый режим), код переносился в репозиторий вручную
- Затронутые компоненты: `src/patrol/patrol/patrol.py` (три параметра, on-set валидация,
  post-set применение, пересоздание таймера), `src/patrol/test/test_patrol.py` (чистые функции
  и тест отказа на объекте ноды), `evidence/pr04/parameters.md`, `report.json`, `ci.yml`
- Характер помощи: схема «проверить весь предложенный набор до изменения состояния, применить
  после принятия, таймер пересоздавать только при смене частоты»; чистые функции `check_value`,
  `validate_values`, `timer_period_for` и тесты к ним (10→5 Гц, 0, отрицательное, NaN, inf,
  границы диапазонов); разбор трассировки отказа — почему `ZeroDivisionError` из post-set
  колбэка пререкается в `spin` и завершает ноду; формулировки `defect`/`root_cause`/
  `proof_after`; отличие сервиса от действия; порядок двух коммитов
- Как результат был проверен независимо: `colcon build` (Summary: 1 package finished);
  `python3 -m pytest test -v` -> `13 passed, 1 skipped`; с временно отключённой проверкой
  тот же набор дал `6 failed, 5 passed` (в т.ч. `ZeroDivisionError`), после возврата проверки
  без правки тестов `11 passed`. Живой прогон: `ros2 param set /patrol publish_hz 0.0` ->
  `Setting parameter failed`, `ros2 param get` остался `10.0`, `/patrol` осталась в
  `ros2 node list --no-daemon`; `publish_hz 5.0` принят, в логе ноды «таймер пересоздан:
  период 0.2000 с (5.0 Гц)»; `turn_rate -0.4` принят, `publish_hz -2.0`, `.nan` и
  `linear_speed 2.0` отклонены, `ros2 param dump` показал прежние значения. С отключённой
  проверкой тот же ноль убил ноду: `ZeroDivisionError`, `[ros2run]: Process exited with
  failure 1`. `ros2 service call /clear std_srvs/srv/Empty '{}'` и `ros2 action list -t`
  выполнены вручную. Все выводы в `evidence/pr04` получены на моей машине
- Известное ограничение: издатель в прогоне опубликован в относительное `cmd_vel` (имя из
  ПР03, лечится remap'ом), поэтому прямое измерение `ros2 topic hz /turtle1/cmd_vel` не
  зафиксировано; смена частоты подтверждена значением параметра, строкой ноды и тестом

# PR05

- Использован ИИ: да
- Модель и версия: Qwen3.8-Flash-Next
- Среда или интерфейс агента: веб-чат (диалоговый режим), код переносился в репозиторий вручную
- Затронутые компоненты: `src/course_bringup/` (пакет, `launch/patrol.launch.py`,
  `course_bringup/pose_relay.py`, `setup.py`, `package.xml`, тесты), `config/qos-overrides.yaml`,
  `evidence/pr05/`, `.github/workflows/ci.yml`
- Характер помощи: структура launch-файла с аргументами `namespace`, `record`, `bag_dir`,
  `subscriber_reliability` и записью через `IfCondition`; относительное имя топика сенсора при
  namespace и абсолютное имя позы turtlesim; профили `QoSProfile` и разбор несовместимости
  best-effort издателя с reliable-подписчиком; порядок прогонов «до/после» и повтор одной и той
  же записи с overrides; тексты `defect`/`root_cause`/`proof_after`
- Как результат был проверен независимо: `colcon build` без ошибок,
  `python3 -m pytest test -v` -> `6 passed, 1 skipped`; `ros2 node list --no-daemon
  --spin-time 6` и `ros2 topic list` показали имена в `/robot_a` и глобального turtlesim;
  `ros2 topic info --verbose` зафиксировал BEST_EFFORT у издателя и RELIABLE у подписчика;
  `timeout 3s ros2 topic echo --qos-reliability reliable --once` -> пусто и код 124,
  `--qos-reliability best_effort --once` -> поза и код 0; `ros2 bag info` -> один поток
  `/robot_a/sensor_pose` ([turtlesim/msg/Pose], `Messages: 1775`); повтор той же записи с
  `config/qos-overrides.yaml` дал 0 и 124 соответственно. Все выводы в `evidence/pr05` получены
  на моей машине, ассистентом не генерировались