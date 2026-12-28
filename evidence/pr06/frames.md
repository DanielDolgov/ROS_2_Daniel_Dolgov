# Дерево tf2 модели `course_ackermann` (ПР06)

Владелец публикации всех преобразований - **`robot_state_publisher`**: единственный издатель
`/tf` и `/tf_static` (`ros2 topic info /tf_static --verbose` -> `Publisher count: 1`,
`Node name: robot_state_publisher`). Входят в него: `robot_description` (Xacro, развёрнутый
при запуске) и `joint_states`. `joint_states` в обязательной части не публикует никто -
`robot_state_publisher` только подписан на этот топик; второго издателя `/tf_static` в стенде нет.

Единицы СИ, оси REP-103 (x - вперёд, y - влево, z - вверх). `base_link` - центр колёсной базы
на уровне земли. `map` и `odom` не публикуются, поэтому в RViz `Fixed Frame = base_link`.

## Фиксированные связи -> `/tf_static` (RELIABLE + TRANSIENT_LOCAL)

| Сочленение | Parent → Child | Ожидаемое xyz, м | rpy, рад | Кто публикует |
| --- | --- | --- | --- | --- |
| `camera_link_joint` | `base_link` → `camera_link` | 0.4450, 0, 0.2360 | 0, 0, 0 | `robot_state_publisher` / `/tf_static` |
| `camera_optical_joint` | `camera_link` → `camera_optical_frame` | 0, 0, 0 | -1.5708, 0, -1.5708 | `robot_state_publisher` / `/tf_static` |
| `lidar_link_joint` | `base_link` → `lidar_link` | 0.2800, 0, 0.3185 | 0, 0, 0 | `robot_state_publisher` / `/tf_static` |
| `imu_link_joint` | `base_link` → `imu_link` | -0.1500, 0, 0.1960 | 0, 0, 0 | `robot_state_publisher` / `/tf_static` |

Позиция `camera_optical_frame` в `base_link` равна позиции камеры (0.4450, 0, 0.2360):
оптическая система REP-103 отличается только осями, не положением. В `/tf_static` её кватернион
`(0.5, -0.5, 0.5, -0.5)` - то же самое, что `rpy (-pi/2, 0, -pi/2)`: `q` и `-q` задают один
и тот же поворот.

## Подвижные связи -> `/tf` (RELIABLE + VOLATILE), только при `joint_states`

| Сочленение | Тип, ось | Parent → Child | Ожидаемое xyz при нулевых углах, м | Кто публикует |
| --- | --- | --- | --- | --- |
| `front_left_steering_joint` | `revolute`, z | `base_link` → `front_left_steering_link` | 0.4000, 0.3400, 0.1200 | `robot_state_publisher` / `/tf` |
| `front_right_steering_joint` | `revolute`, z | `base_link` → `front_right_steering_link` | 0.4000, -0.3400, 0.1200 | `robot_state_publisher` / `/tf` |
| `front_left_wheel_joint` | `continuous`, y | `front_left_steering_link` → `front_left_wheel_link` | 0, 0, 0 | `robot_state_publisher` / `/tf` |
| `front_right_wheel_joint` | `continuous`, y | `front_right_steering_link` → `front_right_wheel_link` | 0, 0, 0 | `robot_state_publisher` / `/tf` |
| `rear_left_wheel_joint` | `continuous`, y | `base_link` → `rear_left_wheel_link` | -0.4000, 0.3400, 0.1200 | `robot_state_publisher` / `/tf` |
| `rear_right_wheel_joint` | `continuous`, y | `base_link` → `rear_right_wheel_link` | -0.4000, -0.3400, 0.1200 | `robot_state_publisher` / `/tf` |

Формулы: `x = ±wheelbase/2`; `|y| = track_width/2 + wheel_width/2`; `z` центра колеса
`= wheel_radius`; `lidar_z = 0.8·wheel_radius + chassis_height + lidar_length/2`;
`camera_x = chassis_length/2 + camera_length/2`; `imu_z = chassis_z`.

## Проверка

`tf2_echo base_link lidar_link` совпал с ожидаемым преобразованием из таблицы. Строки
`Waiting for transform ... frame does not exist` в начале - опрос `canTransform` до заполнения
буфера tf2, а `exit=124` принадлежит `timeout`: `tf2_echo` не завершается сам, признак успеха -
напечатанный `Translation`. Колёс и поворотных кулаков в `frames-fixed.pdf` нет: для
`continuous`/`revolute` нужен источник `joint_states` (по заданию не требуется).

## Владелец каждого преобразования

| Меняющееся преобразование | Владелец | Как проверено |
| --- | --- | --- |
| `/tf_static` (камера, оптический фрейм, лидар, IMU) | `robot_state_publisher` | `ros2 topic info /tf_static --verbose` - `Publisher count: 1` |
| `/tf` (колёса, повороты) | `robot_state_publisher` | `ros2 topic info /tf --verbose` - `Publisher count: 1` |
| `/joint_states` | никто (обязательная часть) | при ручном `ros2 topic pub` - ровно один издатель |

Перед повторным запуском launch прежний процесс останавливается (Ctrl+C в окне launch, затем
`pkill -f robot_state_publisher`): два издателя `/tf_static` дают прыгающее значение, которое
RViz показывает, но не исправляет.

## Дефект стадии 2 (отдельный коммит) и его исправление

| Состояние | `parent` у `lidar_link_joint` | `tf2_echo base_link lidar_link` | `check_urdf` |
| --- | --- | --- | --- |
| Норма (`frames-fixed.pdf`) | `base_link` | 0.280, 0, 0.319 | `root Link: base_link has 7 child(ren)`, exit=0 |
| Дефект (`frames-defect.pdf`) | `camera_link` | 0.725, 0, 0.554 | то же дерево, но `has 6 child(ren)`, exit=0 |
| После исправления (`lidar-parent-fixed.txt`) | `base_link` | 0.280, 0, 0.319 | `has 7 child(ren)`, exit=0 |

Offset сочленения во всех трёх случаях прежний (`0.28 0 0.3185`): позиция звена - не абсолютные
числа, а сумма цепочки, поэтому смена родителя переносит сенсор на позицию родителя. `check_urdf`
ошибочный по смыслу parent принимает - ожидаемые связи зафиксированы в таблице выше и проверяются
тестами `test_sensor_parents_match_contract` и `test_sensor_absolute_positions`.
MD
wc -l evidence/pr06/frames.md; head -3 evidence/pr06/frames.md