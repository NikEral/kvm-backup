"""
Script for backing up kvm qcow2 images in running vm
"""

import libvirt
import subprocess
import logging
import sys
import os
import shutil
import xml.etree.ElementTree as ET
log_file_path = "./backup.log"
logging.basicConfig(
    filename=log_file_path,
    filemode='w',  # Перезаписывать лог-файл при каждом запуске
    level=logging.DEBUG,
    format='[%(asctime)s]: %(message)s',
)

logger = logging.getLogger('logger')


def execute_command(description, command, critical=False):
    """Выполняет системную команду с обработкой ошибок."""
    logger.info(f"{description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        logger.info(f"{description} - Успех")
        logger.debug(f"Result: {result.stdout}")
        return result.stdout
    except subprocess.CalledProcessError as e:
        error_msg = f"{description} - Ошибка (код выхода: {e.returncode}): {e.stderr.strip()}"
        logger.error(error_msg)
        if critical:
            sys.exit(e.returncode)
        else:
            return None


if __name__ == "__main__":
    conn = libvirt.open("qemu:///system")
    domain_list = conn.listAllDomains()
    print(domain_list)
    flags = (libvirt.VIR_DOMAIN_SNAPSHOT_CREATE_DISK_ONLY |  # Только диск
                 libvirt.VIR_DOMAIN_SNAPSHOT_CREATE_ATOMIC |      # Атомарность
                 libvirt.VIR_DOMAIN_SNAPSHOT_CREATE_NO_METADATA | # Без метаданных
                 libvirt.VIR_DOMAIN_SNAPSHOT_CREATE_QUIESCE)      # Заморозка ФС\
    
    for domain in domain_list:
        name = domain.name()
        snapshot_path = f"/tmp/{name}-snapshot.qcow2"
        backup_path = f"/backup/{name}-backup.qcow2"
        root = ET.fromstring(domain.XMLDesc())
        devices = root.findall("./devices/disk[@device='disk']")
        sources = devices[0].find("source").attrib
        print(sources)
        execute_command(
            f"Creating snapshot {snapshot_path}",
            f"virsh snapshot-create-as --domain {name} backup-snapshot -diskspec vda,file={snapshot_path} --disk-only --atomic --quiesce --no-metadata"
        )
        execute_command(
            "Executing blockcommit",
            f"virsh blockcommit {name} vda --active --verbose --pivot"
        )
        logger.info(f"Copying {sources["file"]} to {backup_path}")
        shutil.copy(sources["file"], backup_path)
        logger.info(f"Removing snapshot {snapshot_path}")
        os.remove(snapshot_path)