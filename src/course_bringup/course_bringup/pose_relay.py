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

"""pose_relay: поза turtlesim в best-effort поток и подписчик с настраиваемым QoS."""

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from turtlesim.msg import Pose

POSE_TOPIC = '/turtle1/pose'
SENSOR_TOPIC = 'sensor_pose'
PUBLISH_HZ_DEFAULT = 10.0
STATS_PERIOD = 2.0

RELIABILITY_BY_NAME = {
    'best_effort': QoSReliabilityPolicy.BEST_EFFORT,
    'best-effort': QoSReliabilityPolicy.BEST_EFFORT,
    'reliable': QoSReliabilityPolicy.RELIABLE,
}


def reliability_policy_for(name):
    """Имя профиля -> QoSReliabilityPolicy; неизвестное имя -> ValueError."""
    try:
        return RELIABILITY_BY_NAME[str(name).strip().lower()]
    except KeyError:
        raise ValueError(
            'неизвестный профиль надёжности %r, допустимо: %s'
            % (name, ', '.join(sorted(RELIABILITY_BY_NAME))))


def make_qos(name, depth=10):
    """QoSProfile: выбранная надёжность, keep_last, VOLATILE."""
    return QoSProfile(
        reliability=reliability_policy_for(name),
        history=QoSHistoryPolicy.KEEP_LAST,
        depth=int(depth),
        durability=QoSDurabilityPolicy.VOLATILE,
    )


class PoseRelay(Node):
    """Читает /turtle1/pose, публикует относительный sensor_pose в best effort."""

    def __init__(self):
        super().__init__('pose_relay')
        self.declare_parameter('publish_hz', PUBLISH_HZ_DEFAULT)
        publish_hz = float(self.get_parameter('publish_hz').value)

        self.latest_pose = None
        self.published = 0

        self.sensor_pub = self.create_publisher(
            Pose, SENSOR_TOPIC, make_qos('best_effort'))
        self.pose_sub = self.create_subscription(
            Pose, POSE_TOPIC, self.on_pose, make_qos('reliable'))
        self.timer = self.create_timer(1.0 / publish_hz, self.tick)

        self.get_logger().info(
            'pose_relay: %s -> %s, %.1f Гц, offered=best_effort'
            % (POSE_TOPIC, SENSOR_TOPIC, publish_hz))

    def on_pose(self, message):
        self.latest_pose = message

    def tick(self):
        if self.latest_pose is None:
            return
        self.sensor_pub.publish(self.latest_pose)
        self.published += 1


class PoseMonitor(Node):
    """Подписчик на sensor_pose с профилем надёжности из параметра."""

    def __init__(self):
        super().__init__('pose_monitor')
        self.declare_parameter('reliability', 'reliable')
        self.declare_parameter('depth', 10)

        name = self.get_parameter('reliability').value
        qos = make_qos(name, int(self.get_parameter('depth').value))

        self.received = 0
        self.incompatible = 0

        try:
            self.sub = self.create_subscription(
                Pose, SENSOR_TOPIC, self.on_pose, qos,
                event_callbacks={
                    'incompatible_requested': self.on_incompatible})
        except TypeError:
            # В этой версии rclpy события QoS недоступны - только счётчики.
            self.sub = self.create_subscription(
                Pose, SENSOR_TOPIC, self.on_pose, qos)

        self.stats_timer = self.create_timer(STATS_PERIOD, self.report)
        self.get_logger().info(
            'pose_monitor: requested reliability=%s depth=%d'
            % (name, qos.depth))

    def on_pose(self, message):
        self.received += 1

    def on_incompatible(self, event):
        self.incompatible = event.total_count
        self.get_logger().warn(
            'несовместимый QoS: подписчик не соединяется с издателем '
            'sensor_pose (событий: %d)' % self.incompatible)

    def report(self):
        self.get_logger().info(
            'pose_monitor: получено %d, несовместимых QoS %d'
            % (self.received, self.incompatible))


def _run(node_class):
    rclpy.init()
    node = None
    try:
        node = node_class()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()


def main(args=None):
    _run(PoseRelay)


def monitor_main(args=None):
    _run(PoseMonitor)


if __name__ == '__main__':
    main()