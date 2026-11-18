import os
from glob import glob

from setuptools import find_packages, setup

pkg = "csbl_ros"


def arquivos(padrao):
    return [f for f in glob(padrao) if os.path.isfile(f)]


setup(
    name=pkg,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + pkg]),
        ("share/" + pkg, ["package.xml"]),
        (os.path.join("share", pkg, "launch"), arquivos("launch/*.py")),
        (os.path.join("share", pkg, "config"), arquivos("config/*")),
        (os.path.join("share", pkg, "rviz"), arquivos("rviz/*.rviz")),
        (os.path.join("share", pkg, "mapas", "sintetico"), arquivos("mapas/sintetico/*")),
        (os.path.join("share", pkg, "mapas", "porto_velho"), arquivos("mapas/porto_velho/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Hélio Paulo Leite de Lima",
    maintainer_email="helio@example.com",
    description="Relocalização global de UAV sem GNSS por imagens de satélite (CSBL)",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "sim_node = csbl_ros.nodes.sim_node:main",
            "csbl_node = csbl_ros.nodes.csbl_node:main",
            "avaliador_node = csbl_ros.nodes.avaliador_node:main",
            "mavros_bridge_node = csbl_ros.nodes.mavros_bridge_node:main",
        ],
    },
)
