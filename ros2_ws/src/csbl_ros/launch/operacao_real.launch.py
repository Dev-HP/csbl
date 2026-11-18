"""Launch de Operação Real em Voo (sem sim_node): MAVROS + Câmera Física + Estimador CSBL.

Uso no computador de bordo do drone (ex.: Raspberry Pi / Jetson com PX4 ou ArduPilot):
  ros2 launch csbl_ros operacao_real.launch.py [camera_device:=0] [repassar_gnss:=false]
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = get_package_share_directory("csbl_ros")
    params = os.path.join(share, "config", "params.yaml")
    lc = LaunchConfiguration
    args = [
        DeclareLaunchArgument("mapa_dir", default_value=os.path.join(share, "mapas", "porto_velho")),
        DeclareLaunchArgument("qhat_arquivo", default_value=os.path.join(share, "config", "qhat_porto_velho.json")),
        DeclareLaunchArgument("usar_camera_usb", default_value="true"),
        DeclareLaunchArgument("camera_device", default_value="0"),
        DeclareLaunchArgument("repassar_gnss", default_value="false"),
    ]
    bridge = Node(
        package="csbl_ros",
        executable="mavros_bridge_node",
        name="csbl_mavros_bridge",
        output="screen",
        parameters=[{
            "usar_camera_usb": lc("usar_camera_usb"),
            "camera_device": lc("camera_device"),
            "repassar_gnss": lc("repassar_gnss"),
        }],
    )
    est = Node(
        package="csbl_ros",
        executable="csbl_node",
        name="csbl_estimador",
        output="screen",
        parameters=[params, {"mapa_dir": lc("mapa_dir"), "qhat_arquivo": lc("qhat_arquivo")}],
    )
    return LaunchDescription(args + [bridge, est])
