# ПР04. Параметры ноды patrol: скорость, поворот, частота публикации

ROS 2 Jazzy · `ROS_DOMAIN_ID=16` · Ubuntu 24.04 (WSL2) · пакет `patrol` (`ament_python`)
Тип позы: `ros2 topic type /turtle1/pose` → `turtlesim/msg/Pose`.

Коммиты стадии «Сломать → Доказать»:

| Роль | SHA |
| --- | --- |
| исправное состояние (база) | `1b7af4be75bb49aadc210b55bd780b70d4ada3a5` |
| дефект: проверка `publish_hz` отключена | `d0c5ed678ff565e5c28c6d5dd7f3dc55cd5ad3a9` |
| проверка возвращена | `a5f1bf2dfa033f23576600a8fc25ea89df2b0392` |

Коммит возврата зафиксирован git как `1 file changed, 2 deletions(-)` — то есть удалены
ровно те две строки, что были добавлены в коммите дефекта, код ноды совпадает с базой.

## 1. Сборка и тесты

```
colcon build --symlink-install --packages-select patrol
```
```
Starting >>> patrol
Finished <<< patrol [4.27s]
Summary: 1 package finished [4.66s]
```

Тесты из каталога пакета (`cd src/patrol`), прогон в `tests.txt`:

```
python3 -m pytest test -v
```
```
test/test_copyright.py::test_copyright SKIPPED (No copyright header ...)
test/test_flake8.py::test_flake8 PASSED
test/test_patrol.py::test_no_pose_yields_zero_command PASSED
test/test_patrol.py::test_pose_yields_parameter_command PASSED
test/test_patrol.py::test_normal_change_10_to_5_hz PASSED
test/test_patrol.py::test_rejects_zero PASSED
test/test_patrol.py::test_rejects_negative PASSED
test/test_patrol.py::test_rejects_nan PASSED
test/test_patrol.py::test_rejects_infinity_and_out_of_range PASSED
test/test_patrol.py::test_range_boundaries_are_inclusive PASSED
test/test_patrol.py::test_validation_does_not_change_input PASSED
test/test_patrol.py::test_zero_hz_rejected_without_touching_timer PASSED
test/test_patrol.py::test_valid_hz_recreates_single_timer PASSED
test/test_pep257.py::test_pep257 PASSED
================== 13 passed, 1 skipped, 12 warnings in 1.18s ==================
```

`test_copyright` пропускается шаблоном пакета; фактическая проверка шапок —
`ament_copyright src/patrol` → `No problems found`.

Тест ROS-ноды проверяет то, что в живом графе не измеришь одной командой:

```python
old_timer = patrol_node.timer
result = patrol_node.set_parameters_atomically([Parameter('publish_hz', value=0.0)])
assert not result.successful
assert patrol_node.timer is old_timer      # прежний таймер не заменён
assert patrol_node.publish_hz == 10.0      # значение сохранено
```

## 2. Параметры по умолчанию

```
ros2 param get /patrol publish_hz
```
```
Double value is: 10.0
```

```
ros2 param get /patrol linear_speed
```
```
Double value is: 0.5
```

Стартовые значения нода печатает сама (терминал B):

```
[INFO] ... [patrol]: patrol: 0.50 м/с, 0.30 рад/с, 10.0 Гц
```

## 3. Запуск

* A: `ros2 launch turtle_bringup sim.launch.py`
* B: `ros2 run patrol patrol 2>&1 | tee evidence/pr04/run-fixed.txt`
* C: проверки параметров и графа

Издатель в этом запуске опубликован в относительное `cmd_vel`, поэтому в графе он
`/cmd_vel`, а подписчик `turtlesim` висит на `/turtle1/cmd_vel`:

```
ros2 topic info /turtle1/cmd_vel --verbose
```
```
Type: geometry_msgs/msg/Twist
Publisher count: 0
Subscription count: 1
Node name: turtlesim
```

Разрыв имени — тот же дефект ПР03, он лечится remap'ом `-r cmd_vel:=/turtle1/cmd_vel`
и к параметрам отношения не имеет (в ПР03 доказано отдельно). Он влияет на замеры частоты:
`ros2 topic hz /turtle1/cmd_vel` в этом прогоне не напечатал ни одного замера, потому что
издателя на этом топике не было. Поэтому смена частоты подтверждена значением параметра и
строкой ноды о пересоздании таймера, а прямое измерение `hz` в этом прогоне не зафиксировано.

## 4. Отклонение недопустимой частоты (стадия «Доказать»)

```
ros2 param set /patrol publish_hz 0.0
```
```
Setting parameter failed: publish_hz: 0 вне диапазона [1, 30]
```

```
ros2 param get /patrol publish_hz
```
```
Double value is: 10.0
```

Нода осталась в графе и продолжила работать — того же запроса в дефектном состоянии
хватало, чтобы её убить:

```
ros2 node list --no-daemon --spin-time 2
```
```
/patrol
/turtlesim
```

Терминал B в момент отказа (отклонение печатает сама нода, процесса это не останавливает):

```
[WARN] ... [patrol]: отклонено: publish_hz: 0 вне диапазона [1, 30]
```

## 5. Допустимая смена частоты и пересоздание таймера

```
ros2 param set /patrol publish_hz 5.0
ros2 param get /patrol publish_hz
ros2 param get /patrol linear_speed
```
```
Set parameter successful
Double value is: 5.0
Double value is: 0.5
```

Терминал B — прежний таймер снят и уничтожен, создан один новый с периодом `1 / 5.0`:

```
[INFO] ... [patrol]: таймер пересоздан: период 0.2000 с (5.0 Гц)
```

Одного активного таймера достаточно, чтобы частота стала ровно 5 Гц: при оставшемся
старом таймере сумма публикаций была бы 15 Гц. В тесте это же проверяется структурно —
`node.timer is not old_timer` и `node.timer.is_canceled() is False`.

Смена скорости нового таймера не требует: `tick` каждый вызов читает актуальные поля
команды, поэтому `turn_rate -0.4` принят без пересоздания (в логе новой строки нет):

```
ros2 param set /patrol turn_rate -0.4
```
```
Set parameter successful
```

## 6. Прочие границы и итоговое состояние

```
ros2 param set /patrol publish_hz -2.0
ros2 param set /patrol publish_hz .nan
ros2 param set /patrol linear_speed 2.0
```
```
Setting parameter failed: publish_hz: -2 вне диапазона [1, 30]
Setting parameter failed: publish_hz: nan не является конечным числом
Setting parameter failed: linear_speed: 2 вне диапазона [0, 1]
```

Отклоняются по-разному: вне диапазона и не-конечное число — отдельные причины. Все три
значения после отказов остались прежними:

```
ros2 param dump /patrol
```
```
/patrol:
  ros__parameters:
    linear_speed: 0.5
    publish_hz: 5.0
    start_type_description_service: true
    turn_rate: -0.4
    use_sim_time: false
```

`use_sim_time` и `start_type_description_service` добавлены rclpy, к работе отношения не имеют.

## 7. Стадия «Сломать»: проверка частоты отключена (коммит d0c5ed6)

Тот же запрос `publish_hz 0.0` при отключённой проверке:

```
ros2 param set /patrol publish_hz 0.0
```

Терминал B — параметр принят, падение в post-set колбэке:

```
  File "/opt/ros/jazzy/lib/python3.12/site-packages/rclpy/parameter_service.py", line 117, in _set_parameters_callback
    result = node.set_parameters_atomically([param])
  File "/opt/ros/jazzy/lib/python3.12/site-packages/rclpy/node.py", line 962, in _set_parameters_atomically_common
    self._call_post_set_parameters_callback(parameter_list)
  File "/opt/ros/jazzy/lib/python3.12/site-packages/rclpy/node.py", line 1055, in _call_post_set_parameters_callback
    callback(parameter_list)
  File ".../build/patrol/patrol/patrol.py", line 156, in apply
    self.timer = self.create_timer(1.0 / self.publish_hz, self.tick)
                 ~~~^~~~~~~~~~~~~~~~~
ZeroDivisionError: float division by zero
[ros2run]: Process exited with failure 1
```

Путь ведёт в `build/patrol/...`, а не в `src/...`, потому что `ament_python` с
`--symlink-install` устанавливает пакет через каталог сборки — это тот же исходник.

Тот же сценарий в тесте (прогон в `tests-defect.txt`, `6 failed, 5 passed`):

```
FAILED test_rejects_zero - assert not True
FAILED test_rejects_negative - assert not True
FAILED test_rejects_nan - assert not True
FAILED test_rejects_infinity_and_out_of_range - assert n...
FAILED test_validation_does_not_change_input - assert not True
FAILED test_zero_hz_rejected_without_touching_timer - ZeroDivisionError
```

После возврата проверки тот же набор без единой правки теста (прогон в
`tests-restored.txt`): `11 passed`.

Два вывода из трассировки. Первый: исключение возникло не в `tick`, а в обработчике
сервиса параметров, которое исполнитель вызывает из `spin`, и rclpy пререкает его наружу
(`executors.py:926 raise handler.exception()`) — поэтому гибнет вся нода, а не одна операция.
Второй: к моменту деления `self.timer` уже снят и уничтожен двумя строками выше, а новый
не создан, то есть активное состояние разрушено дважды — таймер потерян, процесс мёртв.
Именно поэтому проверка должна стоять до любых изменений состояния.

## 8. Готовые сервис и действие из лекции

```
ros2 service list -t | grep -E 'clear|reset'
ros2 service type /clear
```
```
/clear [std_srvs/srv/Empty]
/reset [std_srvs/srv/Empty]
std_srvs/srv/Empty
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
```
ros2 service call /clear std_srvs/srv/Empty '{}'
```
```
requester: making request: std_srvs.srv.Empty_Request()
response:
std_srvs.srv.Empty_Response()
```

В терминале A отклик симулятора: `[INFO] ... [turtlesim]: Clearing turtlesim.`
Поза после вызова — байт-в-байт та же (блок выше и ниже совпадают): сервис изменил
состояние рисования (исчез след) и не тронул состояние черепахи. `/reset` — другая
операция с тем же типом, она сбрасывает мир. Замечание: черепашка в этом прогоне
не двигалась (см. раздел 3), поэтому визуально стирание линии не наблюдалось —
подтверждены только выполнение сервиса и неизменность позы.

```
ros2 action list -t
ros2 action info /turtle1/rotate_absolute
ros2 interface show turtlesim/action/RotateAbsolute
```
```
/turtle1/rotate_absolute [turtlesim/action/RotateAbsolute]
Action: /turtle1/rotate_absolute
Action clients: 0
Action servers: 1
    /turtlesim
# The desired heading in radians
float32 theta
---
# The angular displacement in radians to the starting position
float32 delta
---
# The remaining rotation in radians
float32 remaining
```

Вывод `ros2 interface show` показывает три части, разделённые `---`: цель (`theta`),
результат (`delta`) и обратную связь (`remaining`).

```
ros2 action send_goal /turtle1/rotate_absolute turtlesim/action/RotateAbsolute '{target_angle: 1.57}' --feedback
```
```
Failed to populate message fields: AttributeError("'RotateAbsolute_Goal' object has no attribute 'target_angle'")
```

Поле цели называется `theta`, как в определении интерфейса, поэтому корректный вызов:

```
ros2 action send_goal /turtle1/rotate_absolute turtlesim/action/RotateAbsolute '{theta: 1.57}' --feedback
```

В этом прогоне он не выполнялся; цель найдена, её тип и структура зафиксированы
командами выше. Собственный `.action` и action-сервер в обязательную часть не входят.

## 9. Запрос против цели

Запрос сервиса (`/clear`, `std_srvs/srv/Empty`) — однократное обращение: клиент шлёт
`Empty.Request`, сервер выполняет одно действие и сразу возвращает `Empty.Response`;
у запроса нет идентификатора, промежуточного состояния и отмены, а пустой ответ лишь
подтверждает завершение. Цель действия (`/turtle1/rotate_absolute`,
`turtlesim/action/RotateAbsolute`) живёт дольше запроса: она принимается или отклоняется
отдельно, сопровождается `feedback` (`remaining` — сколько осталось доворачивать), может
быть отменена (`EXECUTING → CANCELING → CANCELED`) и завершается `result` (`delta` —
фактическая величина поворота), причём `result` приходит уже после того, как черепашка
довернулась.

## 10. Почему для частоты выбран параметр, а не топик, сервис или действие

| Что хотим от той же черепахи | Механизм | Что наблюдаем |
| --- | --- | --- |
| Задать частоту команд | Параметр | принятое значение и причину отказа |
| Получать текущую позу | Топик | поток `Pose` |
| Очистить нарисованный след | Сервис | ответ на один запрос |
| Повернуться к углу | Действие | прогресс и итог цели |

Настройка меняет поведение ноды во времени и не является очередью команд движения:
команды по-прежнему идут потоком в `cmd_vel`, а параметр лишь определяет, как часто
и с какими числами они формируются.