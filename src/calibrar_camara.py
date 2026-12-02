import cv2
import numpy as np
import imageio.v3 as imageio
import copy
import glob



def load_images(filenames):
    return [imageio.imread(filename) for filename in filenames]


def get_chessboard_points(chessboard_shape, dx, dy):
    points = []
    for y in range(chessboard_shape[1]):
        for x in range(chessboard_shape[0]):
            points.append([x * dx, y * dy, 0])
    return np.array(points, dtype=np.float32)


def show_image(img):
    cv2.imshow("Esquinas detectadas", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    cv2.waitKey(0)
    cv2.destroyAllWindows()


imgs_path = glob.glob("resultados/calibracion/*.png")
imgs_path += glob.glob("resultados/calibracion/*.jpg")
imgs_path += glob.glob("resultados/calibracion/*.jpeg")
imgs = load_images(sorted(imgs_path))
if not imgs:
    raise SystemExit("Pon las fotos del tablero en resultados/calibracion y vuelve a ejecutar.")
if any(img.shape != imgs[0].shape for img in imgs):
    raise SystemExit("Todas las fotos deben tener la misma resolución y formato de color.")

chessboard_shape = (10,7)
lado_cuadrado = 20  # mm
criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.01)
valid_corners = []
chessboard_points = []


for img in imgs:
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    ret, corners = cv2.findChessboardCorners(img, chessboard_shape)
    if ret:
        refined = cv2.cornerSubPix(gray, corners, (3, 3), (-1, -1), criteria)
        valid_corners.append(refined)
        chessboard_points.append(get_chessboard_points(chessboard_shape, lado_cuadrado, lado_cuadrado))
        img_copy = copy.deepcopy(img)
        cv2.drawChessboardCorners(img_copy, chessboard_shape, refined, True)

if len(valid_corners) < 3:
    raise SystemExit("Se necesitan al menos 3 fotos con el tablero detectado. Es mejor usar unas 12 diferentes.")

#calibracion
valid_corners = np.array(valid_corners, dtype=np.float32)
image_size = imgs[0].shape[:2][::-1]
rms, intrinsics, dist_coeffs, rvecs, tvecs = cv2.calibrateCamera(
    chessboard_points, valid_corners, image_size, None, None
)
print("Intrinsics:\n", intrinsics)
print("Distortion coefficients:\n", dist_coeffs)
print("Root mean squared reprojection error:\n", rms)

# Guardar los parámetros para que MindLoop pueda utilizarlos.
np.savez("calibracion.npz", intrinsics=intrinsics, dist_coeffs=dist_coeffs,
         image_size=image_size, rms=rms)
show_image(img_copy)
