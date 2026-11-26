"""Operação real (sem sim_node): MAVROS + ponte + câmera física + estimador CSBL + rosbridge (monitor web).

No computador de bordo (Raspberry Pi / Jetson com PX4 ou ArduPilot):
  ros2 launch csbl_ros operacao_real.launch.py fcu_url:=/dev/ttyACM0:921600 \\
      mapa_dir:=/caminho/mapa_real qhat_arquivo:=/caminho/qhat.json [camera_device:=0] [altitude:=120.0] [fov_deg:=49.0]

FASE 1 do docs/TESTE_DRONE.md: o CSBL só observa; nada é enviado de volta à controladora.
Grave tudo com:  ros2 bag record -a
O padrão de mapa_dir é o mapa SINTÉTICO de demonstração: para voar, passe um mapa real da área.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo
from launch.conditions import IfCondition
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
        DeclareLaunchArgument("altitude", default_value="300.0", description="altura sobre o solo (m) usada pelo estimador"),
        DeclareLaunchArgument("fov_deg", default_value="60.0", description="FOV do lado menor da imagem (graus)"),
        DeclareLaunchArgument("n_reloc", default_value="3", description="salvaguarda: imagens para saltar para longe do KF"),
        DeclareLaunchArgument("raio_max_rastreio", default_value="180.0", description="salvaguarda: raio máximo em RASTREANDO (m)"),
        DeclareLaunchArgument("mavros", default_value="true", description="sobe o mavros_node junto"),
        DeclareLaunchArgument("fcu_url", default_value="/dev/ttyACM0:921600", description="conexão com a controladora"),
        DeclareLaunchArgument("rosbridge", default_value="true", description="WebSocket para a Estação web (aba Ao vivo)"),
        DeclareLaunchArgument("rosbridge_porta", default_value="9090"),
    ]
    mavros = Node(package="mavros", executable="mavros_node", name="mavros", namespace="mavros", output="screen",
                  parameters=[{"fcu_url": lc("fcu_url")}], condition=IfCondition(lc("mavros")))
    bridge = Node(package="csbl_ros", executable="mavros_bridge_node", name="csbl_mavros_bridge", output="screen",
                  parameters=[{"usar_camera_usb": lc("usar_camera_usb"), "camera_device": lc("camera_device"),
                               "repassar_gnss": lc("repassar_gnss")}])
    est = Node(package="csbl_ros", executable="csbl_node", name="csbl_estimador", output="screen",
               parameters=[params, {"mapa_dir": lc("mapa_dir"), "qhat_arquivo": lc("qhat_arquivo"),
                                    "altitude": lc("altitude"), "fov_deg": lc("fov_deg"),
                                    "n_reloc": lc("n_reloc"), "raio_max_rastreio": lc("raio_max_rastreio")}])
    rosbridge = Node(package="rosbridge_server", executable="rosbridge_websocket", name="rosbridge_websocket",
                     output="screen", parameters=[{"port": lc("rosbridge_porta")}], condition=IfCondition(lc("rosbridge")))
    aviso = LogInfo(msg="CSBL em modo observação (Fase 1): a estimativa NÃO comanda a aeronave.")
    return LaunchDescription(args + [aviso, mavros, bridge, est, rosbridge])
