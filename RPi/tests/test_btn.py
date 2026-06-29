# import RPi.GPIO as GPIO
# import time

# # Define the GPIO pin connected to the button
# BUTTON_PIN = 3

# def button_callback(channel):
#     """
#     This function runs every time the button is pressed.
#     'channel' is the GPIO pin number that triggered the event.
#     """
#     print(f"Button pressed on GPIO {channel}!")

# def main():
#     # Use Broadcom (BCM) pin numbering
#     GPIO.setmode(GPIO.BCM)
    
#     # Set up the button pin as an INPUT.
#     # PUD_UP activates the internal resistor pulling the signal to 3.3V.
#     GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    
#     # Add event detection on the falling edge (HIGH to LOW transition).
#     # bouncetime=200 handles "switch bounce" by ignoring rapid double-triggers within 200ms.
#     GPIO.add_event_detect(BUTTON_PIN, GPIO.FALLING, callback=button_callback, bouncetime=200)
    
#     print("Program started. Press the button! (Press Ctrl+C to exit)")
    
#     try:
#         # Keep the main thread alive, doing nothing, while the interrupt listens
#         while True:
#             time.sleep(1)
            
#     except KeyboardInterrupt:
#         print("\nExiting cleanly...")
#     finally:
#         # Reset the GPIO pins to a safe state
#         GPIO.cleanup()

# if __name__ == "__main__":
#     main()




import lgpio
import time

BUTTON_PIN = 3

h = lgpio.gpiochip_open(0)
lgpio.gpio_claim_input(h, BUTTON_PIN)

print("Press the button! (Ctrl+C to exit)")
try:
    while True:
        val = lgpio.gpio_read(h, BUTTON_PIN)
        print(f"Pin state: {val}")
        time.sleep(0.5)
except KeyboardInterrupt:
    pass
finally:
    lgpio.gpiochip_close(h)