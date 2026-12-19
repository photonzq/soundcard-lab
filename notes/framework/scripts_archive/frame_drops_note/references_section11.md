- [FD9] Linux v7.0, `sound/usb/endpoint.c`: `snd_usb_queue_pending_output_urbs` (line 466); `snd_complete_urb` (line
  540), where the last completed transfer of an implicit-feedback playback notifies no xrun (lines 573 to 575); the
  transfers' flags, `URB_NO_TRANSFER_DMA_MAP` only, without `URB_ISO_ASAP` (lines 1258 and 1301).
  https://github.com/torvalds/linux/blob/v7.0/sound/usb/endpoint.c
- [FD10] Linux v7.0, `drivers/usb/host/xhci-ring.c`: the ring-underrun event, reported at debug level (line 2756);
  `xhci_get_isoc_frame_id` (line 3987), which moves a first transfer whose frame is out of range to the first valid
  frame plus one (line 4036); `xhci_queue_isoc_tx`, which writes a Frame ID into a transfer only without
  `URB_ISO_ASAP` and with the Contiguous Frame ID capability, and SIA otherwise (lines 4141 to 4147);
  `xhci_queue_isoc_tx_prepare` (line 4270), which continues a running ring at the next frame ID only with the
  capability (line 4309) and otherwise starts at the current microframe plus the scheduling threshold plus
  `XHCI_CFC_DELAY` (line 4321). `drivers/usb/host/xhci-caps.h`, line 78: `HCC_CFC`, bit 11 of HCCPARAMS1.
  https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-ring.c ;
  https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-caps.h
- [FD11] Public boot logs of Intel xHCI controllers with the line "hcc params 0x200077c1 hci version 0x100": an Arch
  Linux forum thread of October 2018 on a computer whose `lspci` names the controller at 00:14.0 "Intel Corporation
  200 Series PCH USB 3.0 xHCI Controller" (post 5; the log in post 10),
  https://bbs.archlinux.org/viewtopic.php?id=241473 ; and a Linux Mint forum thread of March 2026 on a MacBookPro14,1,
  whose boot log (post of 9 March 2026) shows the same value for the controller at 00:14.0 and, with hci version
  0x110, for a second controller at 07:00.0, https://forums.linuxmint.com/viewtopic.php?t=465296 .
