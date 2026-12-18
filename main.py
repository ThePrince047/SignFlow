"""Launch the Signflow desktop application."""

import argparse


def main():
    parser = argparse.ArgumentParser(
        description="Signflow | Indian Sign Language to text"
    )
    parser.add_argument("--camera", type=int, default=0, help="OpenCV camera index")
    args = parser.parse_args()
    from signflow.app import App

    App(args.camera).mainloop()


if __name__ == "__main__":
    main()
