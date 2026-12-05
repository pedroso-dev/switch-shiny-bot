import board
import digitalio
import storage
import supervisor
import usb_cdc
import usb_hid
import usb_midi

unlock = digitalio.DigitalInOut(board.GP15)
unlock.direction = digitalio.Direction.INPUT
unlock.pull = digitalio.Pull.UP
if unlock.value:
    storage.disable_usb_drive()
    usb_cdc.disable()
unlock.deinit()

usb_midi.disable()
supervisor.set_usb_identification(vid=0x0F0D, pid=0x0092)

REPORT_DESCRIPTOR = bytes.fromhex(
    "05010905A1011500250135004501750195100509190129108102"
    "05012507463B017504950165140939814265009501810126FF00"
    "46FF0009300931093209357508950481020600FF092095018102"
    "0A212695089102C0"
)

switch_gamepad = usb_hid.Device(
    report_descriptor=REPORT_DESCRIPTOR,
    usage_page=0x01,
    usage=0x05,
    report_ids=(0,),
    in_report_lengths=(8,),
    out_report_lengths=(8,),
)

usb_hid.enable((switch_gamepad,))