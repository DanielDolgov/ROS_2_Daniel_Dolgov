from glob import glob
import os

from setuptools import setup

package_name = 'course_description'

setup(
    name=package_name,
    version='0.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'urdf'), glob('urdf/*.xacro')),
        (os.path.join('share', package_name, 'launch'),
         glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.rviz')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='daniel_dolgov',
    maintainer_email='d.dolgov1@g.nsu.ru',
    description='Описание Ackermann-робота: Xacro/URDF, tf2-дерево, запуск',
    license='Apache-2.0',
    tests_require=['pytest'],
)
