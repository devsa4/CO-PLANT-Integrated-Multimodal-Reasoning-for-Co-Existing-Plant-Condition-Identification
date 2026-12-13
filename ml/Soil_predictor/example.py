import json
from soil_artifacts.soil_predictor import soil_report

soil_input = dict(N=250, P=15, K=350, pH=6.8, EC=0.45, OC=0.65,
                  S=12.5, Zn=0.8, Fe=5.2, Cu=0.9, Mn=7.5, B=0.6)

if __name__ == '__main__':
    print(json.dumps(soil_report(soil_input, npk_confirmed=True), indent=2))
