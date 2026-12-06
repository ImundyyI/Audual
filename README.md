# Audual
An FPGA-based video effect generator in response to audio, implemented on the Xilinx Pynq Z2.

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

The script reuses a single SSH connection, so password authentication is only
asked once. For fully non-interactive deploys, install a key with
`ssh-copy-id pynq`.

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
