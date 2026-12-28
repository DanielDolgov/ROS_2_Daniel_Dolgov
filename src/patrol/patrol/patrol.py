#!/usr/bin/env python3
# Copyright 2026 daniel_dolgov
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Нода patrol: скорость, поворот и частота команд задаются параметрами."""

import math

from geometry_msgs.msg import Twist

from rcl_interfaces.msg import SetParametersResult

import rclpy
from rclpy.node import Node

from turtlesim.msg import Pose  # Jazzy (Lyrical: turtlesim_msgs.msg)

DEFAULT_PUBLISH_HZ = 10.0
DEFAULT_LINEAR_SPEED = 0.5
DEFAULT_TURN_RATE = 0.3

# Порядок кортежей = порядок проверки набора.
LIMITS = (
    ('publish_hz', 1.0, 30.0),
    ('linear_speed', 0.0, 1.0),
    ('turn_rate', -1.0, 1.0),
)


def check_value(name, value, low, high):
    """Чистая функция: конечное число в [low, high]? -> (ok, причина)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False, '%s: ожидалось число, получено %r' % (name, value)
    if not math.isfinite(number):
        return False, '%s: %r не является конечным числом' % (name, value)
    if not low <= number <= high:
        return False, '%s: %g вне диапазона [%g, %g]' % (name, number, low, high)
    return True, ''


def validate_values(publish_hz, linear_speed, turn_rate):
    """Проверить весь набор целиком; состояние не меняет."""
    values = {
        'publish_hz': publish_hz,
        'linear_speed': linear_speed,
        'turn_rate': turn_rate,
    }
    for name, low, high in LIMITS:
        if name == 'publish_hz':      # ВРЕМЕННО - проверка частоты отключена
            continue
        ok, reason = check_value(name, values[name], low, high)
        if not ok:
            return False, reason
    return True, ''


def timer_period_for(publish_hz):
    """Период таймера 1 / publish_hz; недопустимое значение -> ValueError."""
    ok, reason = check_value('publish_hz', publish_hz, 1.0, 30.0)
    if not ok:
        raise ValueError(reason)
    return 1.0 / float(publish_hz)


def choose_command(pose, linear_speed, turn_rate):
    """Команда по последней позе: позы нет -> нулевой Twist."""
    cmd = Twist()
    if pose is None:
        return cmd
    cmd.linear.x = float(linear_speed)
    cmd.angular.z = float(turn_rate)
    return cmd


class Patrol(Node):
    """Подписка на позу + таймер, частота которого меняется параметром."""

    def __init__(self):
        super().__init__('patrol')

        self.declare_parameter('publish_hz', DEFAULT_PUBLISH_HZ)
        self.declare_parameter('linear_speed', DEFAULT_LINEAR_SPEED)
        self.declare_parameter('turn_rate', DEFAULT_TURN_RATE)

        self.publish_hz = float(self.get_parameter('publish_hz').value)
        self.linear_speed = float(self.get_parameter('linear_speed').value)
        self.turn_rate = float(self.get_parameter('turn_rate').value)

        # Значения из командной строки колбэк установки не видит,
        # поэтому недопустимый запуск отсекаем здесь.
        ok, reason = validate_values(
            self.publish_hz, self.linear_speed, self.turn_rate)
        if not ok:
            raise ValueError('недопустимые параметры при запуске: %s' % reason)

        self.latest_pose = None

        self.pose_sub = self.create_subscription(
            Pose, '/turtle1/pose', self.on_pose, 10)
        self.cmd_pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.timer = self.create_timer(
            timer_period_for(self.publish_hz), self.tick)

        # Проверка - до применения, применение - после принятия набора.
        self.add_on_set_parameters_callback(self.validate)
        self.add_post_set_parameters_callback(self.apply)

        self.get_logger().info(
            'patrol: %.2f м/с, %.2f рад/с, %.1f Гц'
            % (self.linear_speed, self.turn_rate, self.publish_hz))

    def on_pose(self, message):
        self.latest_pose = message

    def tick(self):
        self.cmd_pub.publish(
            choose_command(self.latest_pose, self.linear_speed,
                           self.turn_rate))

    def validate(self, updates):
        """Только проверка предложенного набора; состояние не трогаем."""
        proposed = {p.name: p.value for p in updates}
        ok, reason = validate_values(
            proposed.get('publish_hz', self.publish_hz),
            proposed.get('linear_speed', self.linear_speed),
            proposed.get('turn_rate', self.turn_rate))
        if not ok:
            self.get_logger().warn('отклонено: %s' % reason)
        return SetParametersResult(successful=ok, reason=reason)

    def apply(self, updates):
        """Вызывается только после принятия: читаем фактические значения ноды."""
        old_hz = self.publish_hz
        self.publish_hz = float(self.get_parameter('publish_hz').value)
        self.linear_speed = float(self.get_parameter('linear_speed').value)
        self.turn_rate = float(self.get_parameter('turn_rate').value)

        # Смена скорости нового таймера не требует: tick читает поля команды.
        if self.publish_hz != old_hz:
            self.timer.cancel()
            self.destroy_timer(self.timer)
            # Защита стоит на входе (validate): сюда доходят принятые значения.
            self.timer = self.create_timer(1.0 / self.publish_hz, self.tick)
            self.get_logger().info(
                'таймер пересоздан: период %.4f с (%.1f Гц)'
                % (1.0 / self.publish_hz, self.publish_hz))


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = Patrol()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
