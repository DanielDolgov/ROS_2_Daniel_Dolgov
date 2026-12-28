# ПР03. Нода `patrol`: подписка, таймер, разрыв имени топика

ROS 2 Jazzy · `ROS_DOMAIN_ID=16` · Ubuntu 24.04 (WSL2) · пакет `patrol` (`ament_python`)

Тип позы определён командой `ros2 topic type /turtle1/pose` → `turtlesim/msg/Pose`.

## 1. Сборка и тесты

```
colcon build --symlink-install --packages-select patrol
```
```
Starting >>> patrol
Finished <<< patrol [4.33s]
Summary: 1 package finished [4.66s]
```

Тесты запускаются из каталога пакета (`cd src/patrol`):
```
python3 -m pytest test -v
```
```
test/test_copyright.py::test_copyright SKIPPED (No copyright header ...)
test/test_flake8.py::test_flake8 PASSED
test/test_patrol.py::test_no_pose_yields_zero_command PASSED
test/test_patrol.py::test_pose_yields_patrol_command PASSED
test/test_patrol.py::test_choose_command_is_pure PASSED
test/test_pep257.py::test_pep257 PASSED
================== 5 passed, 1 skipped, 12 warnings in 0.30s ===================
```
Полный вывод — `tests.txt`.

Замечания:
* `test_copyright` пропускается шаблоном пакета. Фактическая проверка лицензионных шапок
  отдельной командой: `ament_copyright src/patrol` → `No problems found, checked 7 files`.
* Из корня workspace тесты не запускаются: `ament_flake8` без аргумента сканирует текущий каталог
  и падает на файле, сгенерированном colcon
  (`build/turtle_bringup/prefix_override/sitecustomize.py`, 101 > 99 символов из-за абсолютного пути),
  а не на коде пакета. Проверка только исходников: `ament_flake8 src` → `No problems found`.
* Эквивалентный прогон как в CI: `colcon test --packages-select patrol && colcon test-result --verbose`.

Три теста проверяют чистую функцию `choose_command` без ROS-нод: отсутствие позы даёт нулевую
команду, наличие позы — `linear.x = 0.5` и `angular.z = 0.3`, функция не хранит состояние.

## 2. Запуск

* A: `ros2 launch turtle_bringup sim.launch.py`
* B: `ros2 run patrol patrol`
* C: проверки графа

Каждый терминал: `source /opt/ros/jazzy/setup.bash && source install/setup.bash && export ROS_DOMAIN_ID=16`.

```
ros2 node list --no-daemon --spin-time 2
```
```
/patrol
/turtlesim
```

## 3. Стадия «Сломать»: публикация в относительный `cmd_vel`

Симулятор открылся, нода запущена — **черепашка не двигается**.

```
ros2 node info /patrol --no-daemon --spin-time 5
```
```
/patrol
  Subscribers:
    /turtle1/pose: turtlesim/msg/Pose
  Publishers:
    /cmd_vel: geometry_msgs/msg/Twist
    /parameter_events: rcl_interfaces/msg/ParameterEvent
    /rosout: rcl_interfaces/msg/Log
  Service Servers:
    /patrol/describe_parameters: rcl_interfaces/srv/DescribeParameters
    /patrol/get_parameter_types: rcl_interfaces/srv/GetParameterTypes
    /patrol/get_parameters: rcl_interfaces/srv/GetParameters
    /patrol/get_type_description: type_description_interfaces/srv/GetTypeDescription
    /patrol/list_parameters: rcl_interfaces/srv/ListParameters
    /patrol/set_parameters: rcl_interfaces/srv/SetParameters
    /patrol/set_parameters_atomically: rcl_interfaces/srv/SetParametersAtomically
  Service Clients:
  Action Servers:
  Action Clients:
```
* подписка `/turtle1/pose` создана и соединена — приём данных работает;
* издатель опубликовал `/cmd_vel`, а не `/turtle1/cmd_vel`;
* сервисы параметров и пустые секции экшенов — норма.

```
ros2 topic info /cmd_vel --verbose
```
```
Type: geometry_msgs/msg/Twist
Publisher count: 1
Node name: patrol
Node namespace: /
Topic type: geometry_msgs/msg/Twist
Topic type hash: RIHS01_9c45bf16fe0983d80e3cfe750d6835843d265a9a6c46bd2e609fcddde6fb8d2a
Endpoint type: PUBLISHER
GID: 01.0f.c8.4f.1d.0e.35.42.00.00.00.00.00.00.14.03
QoS profile:
  Reliability: RELIABLE
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite
Subscription count: 0
```

```
timeout 10 ros2 topic hz /cmd_vel
```
```
WARNING: topic [/cmd_vel] does not appear to be published yet
average rate: 9.996   min: 0.099s max: 0.101s std dev: 0.00035s window: 12
average rate: 10.001  min: 0.099s max: 0.101s std dev: 0.00032s window: 23
average rate: 9.998   min: 0.099s max: 0.101s std dev: 0.00033s window: 33
average rate: 9.999   min: 0.099s max: 0.101s std dev: 0.00035s window: 44
average rate: 9.998   min: 0.099s max: 0.101s std dev: 0.00037s window: 55
```

```
ros2 topic echo /turtle1/pose --once
```
```
x: 5.544444561004639
y: 5.544444561004639
theta: 0.0
linear_velocity: 0.0
angular_velocity: 0.0
---
```

Толкование: `hz` показывает 10 Гц и это не противоречит сбою — сам `hz` является подписчиком и
подтверждает, что таймер работает. Доказательство разрыва: `Subscription count: 0` у `/cmd_vel`
плюс неподвижная поза в точке спавна с нулевыми скоростями.

**Почему так.** `create_publisher(Twist, 'cmd_vel', 10)` использует относительное имя: оно наследует
namespace ноды, у `/patrol` это `/`, поэтому разрешается в `/cmd_vel`. Симулятор слушает
`/turtle1/cmd_vel`. Тип сообщения, хэш типа и QoS совпадают — не совпало полное имя, а ROS 2
соединяет конечные точки по имени и типу одновременно. Приватное имя `~/cmd_vel` дало бы
`/patrol/cmd_vel`, то есть другой дефект.

## 4. Стадия «Доказать»: тот же код + remap

Исходник не менялся. В B: `Ctrl+C`, затем
```
ros2 run patrol patrol --ros-args -r cmd_vel:=/turtle1/cmd_vel
```
Черепашка пошла по дуге и далее чертит окружность.

```
ros2 node info /patrol --no-daemon --spin-time 5   (фрагмент)
```
```
  Publishers:
    /parameter_events: rcl_interfaces/msg/ParameterEvent
    /rosout: rcl_interfaces/msg/Log
    /turtle1/cmd_vel: geometry_msgs/msg/Twist
```

```
ros2 topic info /turtle1/cmd_vel --verbose
```
```
Type: geometry_msgs/msg/Twist
Publisher count: 1
Node name: patrol
Node namespace: /
Topic type: geometry_msgs/msg/Twist
Topic type hash: RIHS01_9c45bf16fe0983d80e3cfe750d6835843d265a9a6c46bd2e609fcddde6fb8d2a
Endpoint type: PUBLISHER
GID: 01.0f.c8.4f.1b.15.15.0e.00.00.00.00.00.00.14.03
QoS profile:
  Reliability: RELIABLE
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite
Subscription count: 1
Node name: turtlesim
Node namespace: /
Topic type: geometry_msgs/msg/Twist
Topic type hash: RIHS01_9c45bf16fe0983d80e3cfe750d6835843d265a9a6c46bd2e609fcddde6fb8d2a
Endpoint type: SUBSCRIPTION
GID: 01.0f.c8.4f.66.0c.86.6c.00.00.00.00.00.00.1d.04
QoS profile:
  Reliability: RELIABLE
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite
```
Один издатель (`patrol`) и одна подписка (`turtlesim`) на одном топике. GID издателя отличается от
случая «до», значит соединение создано заново при запуске с remap.

**Поток команды за 10 секунд:**
```
timeout 10 ros2 topic hz /turtle1/cmd_vel
```
```
average rate: 9.999  min: 0.099s max: 0.101s std dev: 0.00041s window: 12
average rate: 10.001 min: 0.099s max: 0.101s std dev: 0.00034s window: 23
average rate: 10.000 min: 0.099s max: 0.101s std dev: 0.00033s window: 33
average rate: 10.000 min: 0.099s max: 0.101s std dev: 0.00032s window: 44
average rate: 10.000 min: 0.099s max: 0.101s std dev: 0.00034s window: 55
average rate: 9.999  min: 0.099s max: 0.101s std dev: 0.00033s window: 65
average rate: 9.999  min: 0.099s max: 0.101s std dev: 0.00034s window: 76
```
9.999–10.001 Гц при разбросе 0.0003 с — период таймера 0,1 с выдержан. Таймер не создаёт поток
реального времени, поэтому частота измеренная, а не гарантированная.

**Поза во время движения:**
```
ros2 topic echo /turtle1/pose --once
```
```
A message was lost!!!
        total count change:2
        total count: 2
A message was lost!!!
        total count change:5
        total count: 7
x: 6.65466833114624
y: 5.971636772155762
theta: 0.7298352122306824
linear_velocity: 0.5
angular_velocity: 0.30000001192092896
---
```
`linear_velocity` и `angular_velocity` равны переданной команде, значит `tick` читает состояние,
обновлённое `on_pose`, и симулятор его применяет. Дробный хвост у `0.3` объясняется типами: поля
`turtlesim/msg/Pose` — `float32`, поля `Twist` — `float64`. Рост `theta` от 0 до 0.73 рад — поворот
против часовой стрелки, как и задаёт `angular.z > 0`.
`A message was lost!!!` печатает подписчик внутри самой команды `ros2 topic echo` (поза
публикуется часто, наблюдатель успевает не все снимки); на связь patrol - turtlesim это не влияет.

## 5. Сводка «до / сбой / после»

| Признак | «до» (относительный `cmd_vel`) | «после» (remap) |
| --- | --- | --- |
| Имя издателя в `node info /patrol` | `/cmd_vel` | `/turtle1/cmd_vel` |
| Издатели на `/turtle1/cmd_vel` | 0 | 1 (`patrol`) |
| Подписки на `/turtle1/cmd_vel` | 1 (`turtlesim`) без издателя | 1 (`turtlesim`) |
| `Subscription count` у `/cmd_vel` | 0 | — |
| `ros2 topic hz` | 10 Гц в топик без подписчика | 10 Гц при `Subscription count: 1` |
| `x`, `y` | 5.5444 / 5.5444 | 6.6547 / 5.9716 |
| `theta` | 0.0 | 0.7298 |
| `linear_velocity`, `angular_velocity` | 0.0, 0.0 | 0.5, 0.3 |
| Движение | нет | окружность |

Тип сообщения и QoS во всех случаях были правильными — связывает имена, а не только тип.

## 6. Остановка

В терминале B — `Ctrl+C`, затем в C:
```
ros2 topic echo /turtle1/pose --once
```
```
x: 6.235114097595215
y: 5.696110248565674
theta: 0.4275234043598175
linear_velocity: 0.0
angular_velocity: 0.0
---
```
`linear_velocity` и `angular_velocity` обнулились, а `x`, `y`, `theta` остались на последних
значениях (не вернулись к точке спавна 5.5444 / 5.5444 / 0.0). Patrol команду остановки не
отправлял: издатель перестал существовать вместе с процессом, новых команд нет, и симулятор сам
погасил скорость. Если бы издатель продолжил публиковать `linear.x = 0.5`, черепашка двигалась бы
бесконечно. Исчезновение процесса — не команда торможения.

`theta` меньше измеренного в движении (0.4275 вместо 0.7298) не потому, что черепашка повернула
назад: ориентация приводится к диапазону (-pi, pi], и за время между замерами выполнен ещё один
оборот, после чего угол «перешёл» через pi.

Проверка траектории по тем же числам. Радиус `R = linear.x / angular.z = 0.5 / 0.3 = 1.667`;
центр при старте из (5.5444; 5.5444) с `theta = 0` и повороте налево — (5.5444; 7.2111).
Расстояние от центра до точки остановки = 1.665, то есть черепашка остановилась на той же
окружности. Расчётный курс в этой точке: `atan2(-1.5150; 0.6907) = -1.1423`, плюс pi/2 для движения
против часовой = 0.4285 рад; наблюдённый `theta` = 0.4275 рад, расхождение 0.001 рад. Наблюдение
количественно согласуется с полями `Twist`.

## 7. Роли шагов выполнения

* **`rclpy.init(args=args)`** — поднимает контекст ROS: домен (`ROS_DOMAIN_ID=16`) и участие в DDS.
  Вызывается один раз на процесс и только до создания ноды; без него `create_*` не работает.
* **`Patrol()` — конструктор** — только декларация: создаёт подписку, издателя и таймер. Ни одно
  сообщение ещё не принято и ни один обработчик не вызван, поэтому `latest_pose is None`. Ссылки
  сохраняются в поля (`self.pose_sub`, `self.cmd_pub`, `self.timer`): несохранённый объект удаляет
  сборщик мусора, и конечная точка исчезает из графа без сообщения об ошибке.
* **`rclpy.spin(node)`** — блокирует поток и крутит исполнитель: ждёт событий (новое сообщение,
  истёкший период таймера) и сам вызывает обработчики. Без `spin` таймер не сработает ни разу.
* **`on_pose` (обработчик подписки)** — только сохраняет сообщение в `self.latest_pose`. Он
  исполняется в том же потоке, что и `tick`, поэтому долгая работа в нём остановила бы публикацию:
  обработчик на 160 мс уже не держит 10 Гц. Наличие подписки не означает, что первая поза получена,
  отсюда развилка `pose is None` в `choose_command`.
* **`tick` (обработчик таймера)** — читает последнее известное состояние, а не ждёт следующее
  сообщение; период 0,1 с задаёт намерение 10 Гц, факт подтверждён `ros2 topic hz`.
* **`Ctrl+C`** — SIGINT; rclpy прерывает `spin`, выполняется `finally`: `destroy_node()` и
  `rclpy.try_shutdown()` освобождают сущности. Процесс завершается, издатель исчезает из графа,
  а симулятор прекращает движение по той же причине — из-за отсутствия новых команд.