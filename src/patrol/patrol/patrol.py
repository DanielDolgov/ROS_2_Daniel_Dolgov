# Copyright 2017 Open Source Robotics Foundation, Inc.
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

from geometry_msgs.msg import Twist

import rclpy
from rclpy.node import Node

from turtlesim.msg import Pose      # Jazzy (Lyrical: turtlesim_msgs.msg)


def choose_command(pose):
    """Чистая функция (слайд 16): нет позы -> нулевая команда."""
    cmd = Twist()
    if pose is None:
        return cmd
    cmd.linear.x = 0.5
    cmd.angular.z = 0.3
    return cmd


class Patrol(Node):

    def __init__(self):
        super().__init__('patrol')
        self.latest_pose = None

        self.pose_sub = self.create_subscription(
            Pose, '/turtle1/pose', self.on_pose, 10)

        self.cmd_pub = self.create_publisher(Twist, 'cmd_vel', 10)

        self.timer = self.create_timer(0.1, self.tick)

        self.get_logger().info('patrol: waiting for /turtle1/pose')

    def on_pose(self, message):
        self.latest_pose = message

    def tick(self):
        self.cmd_pub.publish(choose_command(self.latest_pose))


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
