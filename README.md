# Audual
An FPGA-based video effect generator in response to audio, implemented on the Xilinx Pynq Z2.

## Setting up for the board

Before deploying to the Pynq Z2 board, you must configure your development machine's network settings to ensure stable connectivity via SSH. The target device uses the hostname `192.168.2.99` and the user is `xilinx` by default.

**Network Configuration:**
1. **Set Subnet:** Use `nmcli` (NetworkManager Command Line Interface) to configure your machine's ethernet port (`eth0` or similar) to be on the same subnet as the Pynq Z2 board:
   ```bash
   sudo nmcli con add type enp3s0 ifname eth0 con-name pynq ipv4/192.168.2.1/24 ipv4-method manual
   sudo nmcli con up pynq
## Deploying to the board

`deploy.py` uploads the newest bitstream from `src/hw/build` (plus its `.hwh`
and matching `.dtbo`, when present) into the board's Jupyter workspace, along
with a notebook that loads the overlay. It only needs Python 3 and the OpenSSH
client.

Point the SSH alias `pynq` at the board (the board IP goes in `HostName`):

```sshconfig
# ~/.ssh/config
Host pynq
    HostName 192.168.2.99
    User xilinx
```

Then, from the project root:

```bash
python3 deploy.py                    # upload the current build
python3 deploy.py --dtbo design.dtbo # include a device tree overlay
python3 deploy.py --run              # upload, then load the overlay
python3 deploy.py --help             # all options
```

Files are copied to `~/jupyter_notebooks/audual/` on the board and are ready
to open at <http://pynq:9090/notebooks/audual/>.

Vivado generates only the `.bit` and `.hwh`; it does not produce a `.dtbo`.
PYNQ reads the `.hwh` for IP metadata, so a device tree overlay is optional
on the PYNQ-Z2 and is only needed for Linux-driven flows. Pass `--dtbo` if
you generate one separately (for example with the Xilinx device tree
generator from an exported `.xsa`).
